"""请求 / 响应模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    logline: str = ""
    genre: str = "东方玄幻"
    audience: str = "18-35 岁"
    visual_style: str = "3D 动画，电影级光影"
    aspect_ratio: str = "9:16"
    episode_count: int = Field(50, ge=1, le=200)
    episode_duration: int = Field(180, ge=30, le=900)
    budget_total: float = Field(5000.0, ge=0)
    shots_per_episode: int = Field(24, ge=6, le=80)
    auto_start: bool = False
    initial_episodes: int = Field(1, ge=0, le=50)


class ProjectUpdate(BaseModel):
    name: str | None = None
    logline: str | None = None
    budget_total: float | None = None
    status: str | None = None


class BatchRequest(BaseModel):
    start: int = Field(1, ge=1)
    end: int = Field(1, ge=1)


class RegenerateRequest(BaseModel):
    reason: str = ""
    strategy: str = ""  # e.g. strengthen_ref / simplify_motion / switch_model


class StatusResponse(BaseModel):
    ok: bool = True
    message: str = ""
    data: dict[str, Any] | None = None
