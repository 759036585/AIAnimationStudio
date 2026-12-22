"""Agent 基类：统一 LLM 调用、模型调用记录与产出登记。"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable

from app.core.config import settings
from app.core.ids import short_id
from app.models import ModelCall
from app.providers.registry import providers
from app.services.task_engine import TaskContext

from app.prompts.skills import COMMON_RULES


class BaseAgent:
    role: str = "agent"
    skill: str = COMMON_RULES

    def __init__(self) -> None:
        self.llm = providers.llm

    async def ask_json(self, ctx: TaskContext, user_prompt: str, mock_builder: Callable[[], dict],
                       skill: str | None = None, max_tokens: int = 4000,
                       temperature: float = 0.8) -> dict:
        """调用 LLM 并要求返回 JSON；真实模型失败时按配置降级到 Mock。"""
        await ctx.checkpoint()  # 网络 IO 前释放 SQLite 写锁
        started = time.perf_counter()
        result = await self.llm.complete_json(
            system=skill or self.skill,
            user=user_prompt,
            mock_builder=mock_builder,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        latency = int((time.perf_counter() - started) * 1000)
        ctx.session.add(ModelCall(
            id=short_id("CALL", 12), project_id=ctx.project_id, task_id=ctx.task.id,
            kind="llm", provider=result.provider, model=result.model,
            request={"prompt_head": user_prompt[:600]},
            response={"keys": list(result.data.keys())[:20]},
            status=result.status, cost=result.cost, latency_ms=latency,
        ))
        await ctx.spend("llm", result.cost, f"{self.role} LLM 调用")
        return result.data

    def base_prompt(self, ctx: TaskContext) -> str:
        p = ctx.project
        return (
            f"project_id={p.id}\n项目名称：{p.name}\n题材：{p.genre}\n"
            f"目标受众：{p.audience}\n视觉风格：{p.visual_style}\n"
            f"画幅：{p.aspect_ratio}\n集数：{p.episode_count}\n单集时长：{p.episode_duration}s\n"
            f"故事梗概：{p.logline or '（用户未提供，请自行设计）'}\n"
        )


def dump(obj: Any, limit: int = 6000) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False)[:limit]
