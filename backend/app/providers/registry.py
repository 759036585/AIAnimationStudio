"""Provider 注册表：全局单例，Agent 通过它拿模型能力。"""
from __future__ import annotations

from app.providers.audio import build_audio
from app.providers.image import build_image
from app.providers.llm import build_llm
from app.providers.video import build_video


class Providers:
    def __init__(self) -> None:
        self.llm = build_llm()
        self.image = build_image()
        self.video = build_video()
        self.audio = build_audio()

    def describe(self) -> dict:
        return {
            "llm": {"provider": getattr(self.llm, "name", ""), "model": getattr(self.llm, "model", "")},
            "image": {"provider": getattr(self.image, "name", ""), "model": getattr(self.image, "model", "")},
            "video": {"provider": getattr(self.video, "name", ""), "model": getattr(self.video, "model", "")},
            "audio": {"provider": getattr(self.audio, "name", ""), "model": getattr(self.audio, "model", "")},
        }


providers = Providers()
