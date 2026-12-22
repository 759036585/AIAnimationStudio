"""LLM Provider：真实 OpenAI 兼容接口 + 离线 Mock 双通道。

真实失败且 llm_mock_fallback=True 时自动降级，保证 50 集批量生产不会因单次超时中断。
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import httpx

from app.core.config import settings
from app.providers.base import CallResult

logger = logging.getLogger("provider.llm")


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _dump_bad_output(content: str, system: str, user: str) -> None:
    """解析失败时把原始输出与 prompt 落盘，否则线上根本无从排查模型到底返回了什么。"""
    try:
        out_dir = settings.media_path / "logs"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"llm_bad_{int(time.time())}.log"
        path.write_text(
            f"=== SYSTEM ===\n{system}\n\n=== USER ===\n{user}\n\n=== RAW OUTPUT ===\n{content}",
            encoding="utf-8",
        )
        logger.warning("LLM 非法 JSON 已存档：%s", path)
    except Exception:  # noqa: BLE001
        logger.exception("LLM 非法输出存档失败")


class MockLLMProvider:
    name = "mock-llm"
    model = "mock-structured-v1"

    async def complete_json(self, system: str, user: str, mock_builder: Any, max_tokens: int = 4000,
                            temperature: float = 0.8) -> CallResult:
        started = time.perf_counter()
        data = mock_builder() if callable(mock_builder) else {}
        return CallResult(
            data=data,
            provider=self.name,
            model=self.model,
            cost=settings.cost_llm_per_call,
            latency_ms=int((time.perf_counter() - started) * 1000),
            raw={"mode": "mock"},
        )


class OpenAICompatProvider:
    """任意 OpenAI 兼容网关（OpenAI / DeepSeek / Qwen / 本地 vLLM 等）。"""

    def __init__(self) -> None:
        self.name = "openai-compat"
        self.model = settings.llm_model
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key

    async def complete_json(self, system: str, user: str, mock_builder: Any, max_tokens: int = 4000,
                            temperature: float = 0.8) -> CallResult:
        started = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            # max_tokens 只表达正文需求，思维链余量统一在这里补
            "max_tokens": max_tokens + settings.llm_reasoning_reserve,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
                resp.raise_for_status()
                body = resp.json()
            choice = body["choices"][0]
            content = choice["message"]["content"] or ""
            usage = body.get("usage", {})
            if choice.get("finish_reason") == "length":
                # 截断必然产生非法 JSON，直接给出可定位的报错，而不是让下游
                # 只看到一句莫名其妙的 JSONDecodeError 并无意义地重试十几次。
                raise RuntimeError(
                    f"LLM 输出被 max_tokens={payload['max_tokens']} 截断"
                    f"（思维链 {usage.get('completion_tokens_details', {}).get('reasoning_tokens', 0)} tokens，"
                    f"正文仅输出 {len(content)} 字符）。"
                    "请调大 LLM_REASONING_RESERVE，或改用非推理模型做结构化输出"
                )
            try:
                data = _extract_json(content)
            except json.JSONDecodeError:
                _dump_bad_output(content, system, user)
                raise
            return CallResult(
                data=data, provider=self.name, model=self.model,
                cost=settings.cost_llm_per_call,
                latency_ms=int((time.perf_counter() - started) * 1000),
                raw={"usage": usage},
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM 调用失败：%s", exc)
            if settings.llm_mock_fallback:
                data = mock_builder() if callable(mock_builder) else {}
                return CallResult(
                    data=data, provider="mock-llm(fallback)", model="mock-structured-v1",
                    cost=settings.cost_llm_per_call,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    raw={"error": str(exc)}, status="DEGRADED",
                )
            raise


def build_llm() -> Any:
    if settings.llm_provider == "openai" and settings.llm_api_key:
        return OpenAICompatProvider()
    return MockLLMProvider()
