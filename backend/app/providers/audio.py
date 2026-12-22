"""音频 Provider。Mock 直接合成合法 WAV（可播放），真实 TTS 接口预留。"""
from __future__ import annotations

import hashlib
import io
import logging
import math
import struct
import time
import wave

import httpx

from app.core.config import settings
from app.providers._remote import (
    ProviderError, audio_duration, auth_headers, download_media, raise_for_status, unwrap_error,
)
from app.providers.base import MediaResult

logger = logging.getLogger("provider.audio")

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


class ArkAudioProvider(MockAudioProvider):
    """火山方舟 Seed-Audio 语音合成。

    注意：这个模型**不是** OpenAI 兼容的 /audio/speech，而是方舟同步接口
      POST {base}/contents/generations
    音频地址在返回体 content.audios[0].url（24 小时有效，需立刻落盘）。
    音色不是 voice 字段，而是把预置 speaker ID 写成 audio_url 引用：
      {"type": "audio_url", "audio_url": {"url": "speaker://<音色ID>"},
       "role": "reference_audio"}
    """

    name = "ark-seed-audio"

    # 项目内的语义化音色 → 火山预置 speaker ID（2.0 音色，须加 speaker:// 前缀）
    VOICES = {
        "zh_male_calm": ("zh_male_m191_uranus_bigtts", 0, 0),      # 云舟：沉稳旁白/男主
        "zh_male_elegant": ("zh_male_m191_uranus_bigtts", -2, -5),  # 同音色压低放慢，区分角色
        "zh_male_youth": ("zh_male_taocheng_uranus_bigtts", 2, 5),  # 小天：清亮少年音
        "zh_female_cool": ("zh_female_xiaohe_uranus_bigtts", 0, 0),
        "zh_female_sweet": ("zh_female_tianmeitaozi_uranus_bigtts", 0, 0),
        "zh_female_soft": ("zh_female_vv_uranus_bigtts", 0, 0),
        "zh_narrator": ("zh_male_m191_uranus_bigtts", 0, 0),
    }
    DEFAULT_VOICE = "zh_female_vv_uranus_bigtts"

    EMOTIONS = {
        "happy": "情绪明快喜悦", "joy": "情绪明快喜悦",
        "sad": "情绪低沉悲伤", "sorrow": "情绪低沉悲伤",
        "angry": "情绪激动愤怒", "anger": "情绪激动愤怒",
        "fear": "情绪紧张惊惧", "tense": "情绪紧张压抑",
        "calm": "情绪平静克制", "narration": "以旁白口吻平静叙述",
        "determined": "语气坚定有力", "cold": "语气冷淡疏离",
    }

    def __init__(self) -> None:
        self.model = settings.audio_model
        self.base_url = settings.audio_base_url.rstrip("/")
        self.api_key = settings.audio_api_key

    def _speech_rate(self, text: str, duration: float) -> int:
        """台词塞不进镜头时长时自动提速，避免配音比画面长一截。

        中文常规约 4.5 字/秒；speech_rate 取 [-50,100]，100 约为 2 倍速。
        """
        if duration <= 0:
            return 0
        expected = len(text) / 4.5
        if expected <= duration:
            return 0
        return max(0, min(100, int((expected / duration - 1) * 100)))

    async def synthesize(self, text: str, voice_id: str = "", emotion: str = "",
                         duration: float = 3.0, out_name: str = "audio") -> MediaResult:
        started = time.perf_counter()
        speaker, pitch, preset_rate = self.VOICES.get(voice_id, ("", 0, 0))
        tone = self.EMOTIONS.get((emotion or "").lower(), "情绪自然")

        content: list[dict] = []
        if speaker:
            content.append({"type": "audio_url", "audio_url": {"url": f"speaker://{speaker}"},
                            "role": "reference_audio"})
            lead = "请使用 @音频1 的音色"
        else:
            # 未知音色不硬塞非法 speaker ID，改用文字描述声线
            lead = "二十五岁左右年轻主播，清晰自然的普通话嗓音"
            logger.warning("音色 %s 无对应火山 speaker，改用文字描述声线", voice_id)
        # 台词必须明确写出，模型不会自动补写
        content.append({"type": "text",
                        "text": f"{lead}，{tone}，用普通话清晰自然地说道：{text}。无背景音乐。"})

        speech_rate = self._speech_rate(text, duration) or preset_rate
        payload = {
            "model": self.model,
            "content": content,
            "output_format": settings.audio_output_format,
            "audio_config": {
                "sample_rate": settings.audio_sample_rate,
                "speech_rate": speech_rate,
                "pitch_rate": pitch,
                "loudness_rate": 0,
            },
            "watermark": False,
        }
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(f"{self.base_url}/contents/generations",
                                     json=payload, headers=auth_headers(self.api_key))
            raise_for_status(resp, f"Seed-Audio 合成 {out_name}")
            body = resp.json()
        if body.get("error"):
            raise unwrap_error(body, f"Seed-Audio 合成 {out_name}")

        audios = (body.get("content") or {}).get("audios") or []
        if not audios or not audios[0].get("url"):
            raise ProviderError(f"Seed-Audio 未返回音频地址：{str(body)[:500]}")

        ext = {"mpeg": ".mp3"}.get(settings.audio_output_format, f".{settings.audio_output_format}")
        ext = {"ogg_opus": ".ogg"}.get(settings.audio_output_format, ext)
        uri = await download_media(audios[0]["url"], "audio", out_name, ext)

        usage = body.get("usage") or {}
        seconds = round((usage.get("final_duration_ms") or usage.get("duration_ms") or 0) / 1000, 3)
        if not seconds:
            seconds = audio_duration(uri) or max(0.8, len(text) / 4.5)

        return MediaResult(
            uri=uri, provider=self.name, model=self.model,
            generation_id=str(body.get("id") or out_name), duration=seconds,
            cost=settings.cost_audio_per_second * seconds,
            meta={"latency_ms": int((time.perf_counter() - started) * 1000),
                  "voice_id": voice_id, "speaker": speaker or self.DEFAULT_VOICE,
                  "emotion": emotion, "speech_rate": speech_rate, "pitch_rate": pitch,
                  "target_duration": duration, "text": text[:200], "usage": usage},
        )


# 兼容旧命名
OpenAITTSProvider = ArkAudioProvider


def build_audio() -> object:
    if settings.audio_provider == "openai" and settings.audio_api_key:
        return ArkAudioProvider()
    return MockAudioProvider()
