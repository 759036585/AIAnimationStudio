"""视频 Provider。Mock 输出镜头分镜帧（SVG，含镜号/动作/运镜），供剪辑环节合成预览。

真实供应商（Seedance / Kling / Veo / Wan）统一走 VideoProvider 协议：
generate → 提交 → 轮询状态 → 下载，业务代码不感知差异。
"""
from __future__ import annotations

import hashlib
import time

from app.core.config import settings
from app.providers.base import MediaResult

from app.providers.image import _esc

ASPECT = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1024, 1024)}
GRADIENTS = [("#0b1020", "#1d4ed8"), ("#170b20", "#7e22ce"), ("#0b1a17", "#0f766e"),
             ("#20120b", "#b45309"), ("#160b1a", "#be123c")]


def _frame_svg(shot_id: str, prompt: str, action: str, camera: str,
               aspect: str, index: int, duration: float) -> str:
    w, h = ASPECT.get(aspect, ASPECT["9:16"])
    seed = int(hashlib.md5(shot_id.encode()).hexdigest()[:8], 16)
    c1, c2 = GRADIENTS[seed % len(GRADIENTS)]
    horizon = int(h * 0.62)
    rays = []
    for i in range(9):
        x = int(w * i / 8)
        rays.append(f'<line x1="{x}" y1="{horizon}" x2="{w//2}" y2="{h}" stroke="#fff" stroke-opacity="0.05" stroke-width="2"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/></linearGradient></defs>
<rect width="100%" height="100%" fill="url(#sky)"/>
<circle cx="{w//2}" cy="{horizon}" r="{int(w*0.22)}" fill="#ffffff" opacity="0.10"/>
<rect x="0" y="{horizon}" width="100%" height="{h-horizon}" fill="#000000" opacity="0.35"/>
{''.join(rays)}
<rect x="24" y="24" width="{w-48}" height="46" rx="10" fill="#000" opacity="0.45"/>
<text x="40" y="56" fill="#fff" font-size="22" font-family="monospace">{_esc(shot_id)} · #{index:02d} · {duration:.1f}s</text>
<rect x="24" y="{h-250}" width="{w-48}" height="226" rx="16" fill="#000" opacity="0.55"/>
<text x="44" y="{h-206}" fill="#fde68a" font-size="20" font-family="monospace">CAM: {_esc(camera)}</text>
<text x="44" y="{h-168}" fill="#e5e7eb" font-size="19" font-family="Microsoft YaHei, sans-serif">{_esc(action[:26])}</text>
<text x="44" y="{h-134}" fill="#e5e7eb" font-size="19" font-family="Microsoft YaHei, sans-serif">{_esc(action[26:52])}</text>
<text x="44" y="{h-96}" fill="#94a3b8" font-size="16" font-family="Microsoft YaHei, sans-serif">{_esc(prompt[:44])}</text>
<text x="44" y="{h-60}" fill="#64748b" font-size="15" font-family="Microsoft YaHei, sans-serif">MOCK FRAME · 未接入真实视频模型</text>
</svg>"""


class MockVideoProvider:
    name = "mock-video"
    model = "storyboard-frame"

    async def generate(self, prompt: str, reference_images: list[str] | None = None,
                       duration: float = 7.5, aspect_ratio: str = "9:16",
                       out_name: str = "shot", seed: int | None = None,
                       action: str = "", camera: str = "static", index: int = 1) -> MediaResult:
        started = time.perf_counter()
        out_dir = settings.media_path / "shots"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{out_name}.svg"
        path.write_text(
            _frame_svg(out_name, prompt, action or prompt, camera, aspect_ratio, index, duration),
            encoding="utf-8",
        )
        return MediaResult(
            uri=f"/media/shots/{path.name}", provider=self.name, model=self.model,
            generation_id=f"mockvid_{out_name}", duration=duration,
            cost=settings.cost_video_per_second * duration,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000),
                  "reference_images": reference_images or [],
                  "prompt": (prompt or "")[:800], "aspect_ratio": aspect_ratio},
        )


class RemoteVideoProvider(MockVideoProvider):
    """真实视频供应商骨架：接入时补齐 submit/poll/download 三步即可。"""

    def __init__(self) -> None:
        self.name = settings.video_provider
        self.model = settings.video_model
        self.base_url = settings.video_base_url.rstrip("/")

    async def generate(self, prompt: str, reference_images: list[str] | None = None,
                       duration: float = 7.5, aspect_ratio: str = "9:16",
                       out_name: str = "shot", seed: int | None = None,
                       action: str = "", camera: str = "static", index: int = 1) -> MediaResult:
        raise NotImplementedError(
            f"{self.name} 供应商适配尚未实现：请在 providers/video.py 中实现 "
            "submit() / poll() / download() 三段逻辑"
        )


def build_video() -> object:
    if settings.video_provider != "mock" and settings.video_api_key:
        return RemoteVideoProvider()
    return MockVideoProvider()
