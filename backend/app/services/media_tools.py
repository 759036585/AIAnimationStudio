"""ffmpeg / ffprobe 可执行文件定位。

优先使用 .env 里配置的 FFMPEG_PATH / FFPROBE_PATH（系统安装版）；
找不到时回退到 imageio-ffmpeg 自带的二进制（pip 依赖，免系统安装），
避免"没装 ffmpeg"导致真实视频生成后仍只能输出预览包。
"""
from __future__ import annotations

import shutil
from functools import lru_cache

from app.core.config import settings


@lru_cache
def ffmpeg_bin() -> str | None:
    if settings.ffmpeg_path and shutil.which(settings.ffmpeg_path):
        return settings.ffmpeg_path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


@lru_cache
def ffprobe_bin() -> str | None:
    # imageio-ffmpeg 只带 ffmpeg，不带 ffprobe
    if settings.ffprobe_path and shutil.which(settings.ffprobe_path):
        return settings.ffprobe_path
    return None
