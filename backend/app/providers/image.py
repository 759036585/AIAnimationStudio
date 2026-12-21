"""图像 Provider。Mock 生成 SVG 参考图（浏览器可直接预览），真实接口预留。"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

from app.core.config import settings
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


class OpenAIImageProvider(MockImageProvider):
    """真实图像接口占位：接入时替换 generate 实现，其余链路不变。"""

    name = "openai-image"

    def __init__(self) -> None:
        self.model = settings.image_model


def build_image() -> object:
    if settings.image_provider == "openai" and settings.image_api_key:
        return OpenAIImageProvider()
    return MockImageProvider()
