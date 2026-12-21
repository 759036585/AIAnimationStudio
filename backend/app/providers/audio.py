"""音频 Provider。Mock 直接合成合法 WAV（可播放），真实 TTS 接口预留。"""
from __future__ import annotations

import hashlib
import io
import math
import struct
import time
import wave

from app.core.config import settings
from app.providers.base import MediaResult

RATE = 22050


class MockAudioProvider:
    name = "mock-tts"
    model = "sine-placeholder"

    async def synthesize(self, text: str, voice_id: str = "", emotion: str = "",
                         duration: float = 3.0, out_name: str = "audio") -> MediaResult:
        started = time.perf_counter()
        out_dir = settings.media_path / "audio"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{out_name}.wav"

        seed = int(hashlib.md5(f"{text}{voice_id}".encode()).hexdigest()[:8], 16)
        base = 160 + (seed % 160)          # 不同角色不同基频 → 音色可区分
        seconds = max(0.8, min(float(duration or 3.0), 30.0))
        frames = int(RATE * seconds)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(RATE)
            data = bytearray()
            chunk = int(RATE * 0.18)
            for i in range(frames):
                cycle = (i // chunk) % 4
                amp = 0.0 if cycle == 3 else 0.18
                env = min(1.0, (i % chunk) / (RATE * 0.02))
                val = amp * env * math.sin(2 * math.pi * base * i / RATE)
                data += struct.pack("<h", int(val * 32767))
            wf.writeframes(bytes(data))
        path.write_bytes(buf.getvalue())

        return MediaResult(
            uri=f"/media/audio/{path.name}", provider=self.name, model=self.model,
            generation_id=f"mocktts_{out_name}", duration=seconds,
            cost=settings.cost_audio_per_second * seconds,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000),
                  "voice_id": voice_id, "text": text[:200]},
        )


class OpenAITTSProvider(MockAudioProvider):
    name = "openai-tts"

    def __init__(self) -> None:
        self.model = settings.audio_model


def build_audio() -> object:
    if settings.audio_provider == "openai" and settings.audio_api_key:
        return OpenAITTSProvider()
    return MockAudioProvider()
