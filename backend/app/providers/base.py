"""Provider 统一接口。业务 / Agent 代码只依赖这些协议，不感知具体供应商。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class CallResult:
    data: dict = field(default_factory=dict)
    provider: str = ""
    model: str = ""
    cost: float = 0.0
    latency_ms: int = 0
    raw: dict = field(default_factory=dict)
    status: str = "SUCCESS"


@dataclass
class MediaResult:
    uri: str = ""
    provider: str = ""
    model: str = ""
    generation_id: str = ""
    duration: float = 0.0
    cost: float = 0.0
    meta: dict = field(default_factory=dict)
    status: str = "SUCCESS"


@runtime_checkable
class LLMProvider(Protocol):
    async def complete_json(
        self,
        system: str,
        user: str,
        mock_builder: Any,
        max_tokens: int = 4000,
        temperature: float = 0.8,
    ) -> CallResult: ...


@runtime_checkable
class ImageProvider(Protocol):
    async def generate(self, prompt: str, negative_prompt: str, size: str, out_name: str) -> MediaResult: ...


@runtime_checkable
class VideoProvider(Protocol):
    async def generate(
        self, prompt: str, reference_images: list[str], duration: float, aspect_ratio: str,
        out_name: str, seed: int | None = None,
    ) -> MediaResult: ...


@runtime_checkable
class AudioProvider(Protocol):
    async def synthesize(self, text: str, voice_id: str, emotion: str, duration: float, out_name: str) -> MediaResult: ...
