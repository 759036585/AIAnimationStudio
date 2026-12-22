"""视频 Provider。Mock 输出镜头分镜帧（SVG，含镜号/动作/运镜），供剪辑环节合成预览。

真实供应商（Seedance / Kling / Veo / Wan）统一走 VideoProvider 协议：
generate → 提交 → 轮询状态 → 下载，业务代码不感知差异。
"""
from __future__ import annotations

import base64
import hashlib
import logging
import time

import httpx

from app.core.config import settings
from app.providers._remote import (
    ProviderError, auth_headers, download_media, poll_until, raise_for_status, unwrap_error,
)
from app.providers.base import MediaResult
from app.services.storage import url_to_path

from app.providers.image import _esc

logger = logging.getLogger("provider.video")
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


class ArkVideoProvider(MockVideoProvider):
    """火山方舟 Seedance 视频生成：创建任务 → 轮询 → 下载落盘。

    接口（官方 Content Generation API）：
      POST {base}/contents/generations/tasks        创建，返回顶层 id
      GET  {base}/contents/generations/tasks/{id}   轮询 status
      成功时视频地址在 content.video_url（24 小时有效，必须马上落盘）

    失败抛 ProviderError，绝不退化成 Mock 分镜帧冒充真视频。
    """

    name = "ark-seedance"
    RATIOS = {"16:9", "4:3", "1:1", "3:4", "9:16", "21:9", "adaptive"}
    # Seedance 2.0-fast：4~15 秒整数，480p / 720p
    MIN_DURATION, MAX_DURATION = 4, 15

    def __init__(self) -> None:
        self.model = settings.video_model
        self.base_url = settings.video_base_url.rstrip("/")
        self.api_key = settings.video_api_key

    # ---- 参数规整 ----
    def _duration(self, duration: float) -> int:
        try:
            value = int(round(float(duration)))
        except (TypeError, ValueError):
            value = 5
        return max(self.MIN_DURATION, min(self.MAX_DURATION, value))

    def _ratio(self, aspect_ratio: str) -> str:
        return aspect_ratio if aspect_ratio in self.RATIOS else "adaptive"

    @staticmethod
    def _image_url(ref: str) -> str | None:
        """把参考资产转成火山可读取的图片地址。

        reference_assets 里存的是 CHAR_001_REF_01 这类资产名（即生图时的 out_name），
        本地文件火山访问不到，必须转成 base64 data URI。SVG 占位图不支持，直接跳过。
        """
        if not ref:
            return None
        if ref.startswith(("http://", "https://", "data:")):
            return ref
        if ref.startswith("/media/"):
            candidates = [url_to_path(ref)]
        else:
            base = settings.media_path / "images"
            candidates = [base / f"{ref}{ext}" for ext in (".png", ".jpg", ".jpeg", ".webp")]
        for path in candidates:
            if not path or not path.exists() or path.suffix.lower() == ".svg":
                continue
            mime = {".png": "image/png", ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(path.suffix.lower())
            if not mime:
                continue
            b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{b64}"
        return None

    async def generate(self, prompt: str, reference_images: list[str] | None = None,
                       duration: float = 7.5, aspect_ratio: str = "9:16",
                       out_name: str = "shot", seed: int | None = None,
                       action: str = "", camera: str = "static", index: int = 1) -> MediaResult:
        started = time.perf_counter()
        seconds = self._duration(duration)
        content: list[dict] = [{"type": "text", "text": prompt}]

        # 首帧图：保持角色/场景一致性的关键。只取第一张可用图，避免请求体过大。
        used_ref = ""
        for ref in (reference_images or []):
            url = self._image_url(str(ref))
            if url:
                content.append({"type": "image_url", "image_url": {"url": url},
                                "role": "first_frame"})
                used_ref = str(ref)
                break
        if reference_images and not used_ref:
            logger.warning("%s 的参考资产 %s 没有可用的位图（SVG 占位图不能作首帧），退化为文生视频",
                           out_name, reference_images)

        payload = {
            "model": self.model,
            "content": content,
            "resolution": settings.video_resolution,
            "ratio": self._ratio(aspect_ratio),
            "duration": seconds,
            "generate_audio": settings.video_generate_audio,
            "watermark": False,
        }
        headers = auth_headers(self.api_key)
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(f"{self.base_url}/contents/generations/tasks",
                                     json=payload, headers=headers)
            raise_for_status(resp, f"Seedance 创建任务 {out_name}")
            task_id = (resp.json() or {}).get("id")
        if not task_id:
            raise ProviderError(f"Seedance 未返回任务 id：{out_name}")

        logger.info("Seedance 任务已提交 %s（%s，%ss，%s）", task_id, out_name, seconds, aspect_ratio)
        body = await poll_until(
            f"{self.base_url}/contents/generations/tasks/{task_id}", headers,
            is_done=lambda b: b.get("status") in {"succeeded", "failed", "cancelled", "expired"},
            interval=settings.video_poll_interval, timeout=settings.video_poll_timeout,
            what=f"Seedance {out_name}",
        )
        status = body.get("status")
        if status != "succeeded":
            raise unwrap_error(body, f"Seedance 任务 {task_id} 状态 {status}")
        video_url = ((body.get("content") or {}).get("video_url"))
        if not video_url:
            raise ProviderError(f"Seedance 任务 {task_id} 成功但无 video_url：{str(body)[:500]}")

        uri = await download_media(video_url, "shots", out_name, ".mp4")
        return MediaResult(
            uri=uri, provider=self.name, model=self.model,
            generation_id=task_id, duration=float(seconds),
            cost=settings.cost_video_per_second * seconds,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000),
                  "requested_duration": duration, "duration": seconds,
                  "resolution": settings.video_resolution, "ratio": self._ratio(aspect_ratio),
                  "generate_audio": settings.video_generate_audio,
                  "first_frame": used_ref, "reference_images": reference_images or [],
                  "prompt": (prompt or "")[:800], "aspect_ratio": aspect_ratio},
        )


# 兼容旧命名
RemoteVideoProvider = ArkVideoProvider


def build_video() -> object:
    if settings.video_provider != "mock" and settings.video_api_key:
        return ArkVideoProvider()
    return MockVideoProvider()
