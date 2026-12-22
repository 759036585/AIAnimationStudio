"""真实供应商共用的 HTTP、落盘与轮询工具。

两条硬性约定：
1. 供应商返回的媒体 URL 大多是带签名的临时链接（几小时后失效），必须立刻
   下载到本地 media 目录，业务层只保存 /media/... 的本地 URI。
2. 所有远程调用都要能把「供应商原始报错」透出来，否则线上只会看到一句
   400/500，根本无从判断是模型名、参数还是鉴权问题。
"""
from __future__ import annotations

import asyncio
import base64
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings

# 常见扩展名 → MIME，用于从响应头推断落盘后缀
_EXT_BY_MIME = {
    "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
    "video/mp4": ".mp4", "video/webm": ".webm",
    "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav",
    "audio/x-wav": ".wav", "audio/ogg": ".ogg", "audio/flac": ".flac",
    "audio/aac": ".aac", "audio/pcm": ".pcm",
}


class ProviderError(RuntimeError):
    """供应商调用失败，message 里带上对方返回的原文，便于定位。"""


def auth_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def raise_for_status(resp: httpx.Response, what: str) -> None:
    if resp.status_code < 400:
        return
    body = resp.text[:1200]
    hint = ""
    try:
        code = (resp.json().get("error") or {}).get("code", "")
    except Exception:  # noqa: BLE001
        code = ""
    if code == "ModelNotOpen":
        # /models 能列出某个模型 ≠ 该模型已开通，这个坑不点破很难自查
        hint = (" ｜ 该模型尚未在火山方舟控制台开通：请前往 console.volcengine.com/ark 的"
                "「模型开通管理」开通后再试，或把 .env 中对应的 PROVIDER 改为 mock")
    elif code == "InvalidParameter":
        hint = " ｜ 参数不被该模型接受，请核对模型版本支持的取值（尺寸/时长/分辨率等）"
    elif resp.status_code == 401:
        hint = " ｜ 鉴权失败，请检查 .env 中对应的 API_KEY"
    # 不要把 API Key 打进日志，只保留对方返回的错误体
    raise ProviderError(f"{what} HTTP {resp.status_code}：{body}{hint}")


def unwrap_error(body: dict[str, Any], what: str) -> ProviderError:
    err = body.get("error") or {}
    if isinstance(err, dict):
        detail = err.get("message") or str(err)
        code = err.get("code") or ""
    else:
        detail, code = str(err), ""
    return ProviderError(f"{what}：{code} {detail}".strip())


async def save_bytes(data: bytes, sub_dir: str, out_name: str, ext: str) -> str:
    """写入 media/<sub_dir>/<out_name><ext>，返回 /media/... URI。"""
    out_dir = settings.media_path / sub_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{out_name}{ext}"
    # 写文件是同步小 IO，直接写即可；大文件由 download_media 走流式
    path.write_bytes(data)
    return f"/media/{sub_dir}/{path.name}"


async def save_b64(b64: str, sub_dir: str, out_name: str, ext: str) -> str:
    return await save_bytes(base64.b64decode(b64), sub_dir, out_name, ext)


async def download_media(url: str, sub_dir: str, out_name: str, default_ext: str,
                         timeout: float = 300.0) -> str:
    """把远程媒体流式落盘，后缀优先取 Content-Type。"""
    out_dir = settings.media_path / sub_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        async with client.stream("GET", url) as resp:
            raise_for_status(resp, f"下载媒体 {out_name}")
            mime = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            ext = _EXT_BY_MIME.get(mime, default_ext)
            path = out_dir / f"{out_name}{ext}"
            with path.open("wb") as fh:
                async for chunk in resp.aiter_bytes(chunk_size=1 << 16):
                    fh.write(chunk)
    return f"/media/{sub_dir}/{path.name}"


async def poll_until(done_url: str, headers: dict[str, str], is_done, interval: float,
                     timeout: float, what: str):
    """通用轮询：is_done(body) 返回 True 表示结束（成功或失败由调用方判断）。"""
    deadline = time.monotonic() + timeout
    async with httpx.AsyncClient(timeout=min(60.0, timeout)) as client:
        while True:
            resp = await client.get(done_url, headers=headers)
            raise_for_status(resp, f"{what} 查询")
            body = resp.json()
            if is_done(body):
                return body
            if time.monotonic() > deadline:
                raise ProviderError(f"{what} 超过 {timeout}s 仍未完成，最后状态：{str(body)[:400]}")
            await asyncio.sleep(interval)


def audio_duration(path_uri: str) -> float:
    """尽力读出音频真实时长，读不到返回 0（调用方回退到估算值）。"""
    from app.services.storage import url_to_path

    path = url_to_path(path_uri)
    if not path or not path.exists():
        return 0.0
    if path.suffix.lower() == ".wav":
        import wave
        try:
            with wave.open(str(path), "rb") as wf:
                return round(wf.getnframes() / float(wf.getframerate()), 3)
        except Exception:  # noqa: BLE001
            return 0.0
    # mp3/ogg 等容器交给 ffprobe；没装就返回 0
    import json
    import subprocess

    from app.services.media_tools import ffprobe_bin
    probe = ffprobe_bin()
    if not probe:
        return 0.0
    try:
        out = subprocess.run(
            [probe, "-v", "quiet", "-print_format", "json",
             "-show_format", str(path)],
            capture_output=True, timeout=30, check=True,
        )
        return round(float(json.loads(out.stdout)["format"]["duration"]), 3)
    except Exception:  # noqa: BLE001
        return 0.0
