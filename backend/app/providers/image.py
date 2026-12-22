"""图像 Provider。Mock 生成 SVG 参考图（浏览器可直接预览），真实接口预留。"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import httpx

from app.core.config import settings
from app.providers._remote import (
    ProviderError, auth_headers, download_media, raise_for_status, save_b64,
)
from app.providers.base import MediaResult

PALETTE = [("#1e3a8a", "#7c3aed"), ("#0f766e", "#22d3ee"), ("#7c2d12", "#f59e0b"),
           ("#4c1d95", "#ec4899"), ("#164e63", "#34d399")]


def _svg(title: str, subtitle: str, name: str, w: int = 768, h: int = 1024) -> str:
    seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
    c1, c2 = PALETTE[seed % len(PALETTE)]
    shapes = []
    for i in range(7):
        cx = (seed >> (i * 4)) % w
        cy = (seed >> (i * 3 + 5)) % h
        r = 40 + ((seed >> i) % 90)
        shapes.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#ffffff" opacity="0.06"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/></linearGradient></defs>
<rect width="100%" height="100%" fill="url(#g)"/>
{''.join(shapes)}
<rect x="40" y="{h-190}" width="{w-80}" height="150" rx="20" fill="#000000" opacity="0.45"/>
<text x="64" y="{h-128}" fill="#ffffff" font-size="34" font-family="Microsoft YaHei, sans-serif">{_esc(title)}</text>
<text x="64" y="{h-84}" fill="#e5e7eb" font-size="20" font-family="Microsoft YaHei, sans-serif">{_esc(subtitle[:46])}</text>
<text x="64" y="60" fill="#ffffff" opacity="0.7" font-size="18" font-family="monospace">MOCK REFERENCE</text>
</svg>"""


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class MockImageProvider:
    name = "mock-image"
    model = "svg-placeholder"

    async def generate(self, prompt: str, negative_prompt: str = "", size: str = "1024x1024",
                       out_name: str = "image") -> MediaResult:
        started = time.perf_counter()
        out_dir = settings.media_path / "images"
        out_dir.mkdir(parents=True, exist_ok=True)
        path: Path = out_dir / f"{out_name}.svg"
        title = out_name
        path.write_text(_svg(title, prompt, out_name), encoding="utf-8")
        return MediaResult(
            uri=f"/media/images/{path.name}", provider=self.name, model=self.model,
            generation_id=f"mockimg_{out_name}",
            cost=settings.cost_image_per_image,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000), "prompt": prompt[:500]},
        )


class ArkImageProvider(MockImageProvider):
    """火山方舟 Seedream 文生图（OpenAI 兼容 /images/generations）。

    与占位的旧实现不同，这里真正发起 HTTP 调用并把图片落盘。
    失败一律抛 ProviderError（含供应商原文），绝不静默退回 Mock SVG 冒充真图。
    """

    name = "ark-seedream"

    def __init__(self) -> None:
        self.model = settings.image_model
        self.base_url = settings.image_base_url.rstrip("/")
        self.api_key = settings.image_api_key

    async def generate(self, prompt: str, negative_prompt: str = "", size: str = "1024x1024",
                       out_name: str = "image") -> MediaResult:
        started = time.perf_counter()
        # Seedream 没有独立的 negative_prompt 字段，负向约束拼进提示词
        full_prompt = prompt if not negative_prompt else f"{prompt}\n避免出现：{negative_prompt}"
        payload: dict = {
            "model": self.model,
            "prompt": full_prompt,
            "size": size,
            "response_format": "url",
            "watermark": False,
        }
        headers = auth_headers(self.api_key)
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(f"{self.base_url}/images/generations",
                                     json=payload, headers=headers)
            raise_for_status(resp, f"Seedream 生图 {out_name}")
            body = resp.json()

        items = body.get("data") or []
        if not items:
            raise ProviderError(f"Seedream 未返回图片：{str(body)[:600]}")
        item = items[0]
        if item.get("b64_json"):
            uri = await save_b64(item["b64_json"], "images", out_name, ".png")
        elif item.get("url"):
            # 签名 URL 有时效，必须立刻落盘
            uri = await download_media(item["url"], "images", out_name, ".png")
        else:
            raise ProviderError(f"Seedream 返回体缺少 url/b64_json：{str(item)[:400]}")

        return MediaResult(
            uri=uri, provider=self.name, model=self.model,
            generation_id=str(body.get("id") or body.get("created") or out_name),
            cost=settings.cost_image_per_image,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000),
                  "prompt": full_prompt[:500], "size": size,
                  "revised_prompt": item.get("revised_prompt", ""),
                  "usage": body.get("usage", {})},
        )


# 兼容旧命名：配置里 image_provider=openai 时同样走真实方舟接口
OpenAIImageProvider = ArkImageProvider


def build_image() -> object:
    if settings.image_provider == "openai" and settings.image_api_key:
        return ArkImageProvider()
    return MockImageProvider()
