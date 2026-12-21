"""系统信息：健康检查、Provider 状态、Agent 白名单。"""
from __future__ import annotations

import shutil

from fastapi import APIRouter

from app.agents.registry import list_agents
from app.core.config import settings
from app.providers.registry import providers

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health")
async def health() -> dict:
    return {"ok": True, "app": settings.app_name, "debug": settings.debug}


@router.get("/providers")
async def provider_status() -> dict:
    return {
        "providers": providers.describe(),
        "ffmpeg": bool(shutil.which(settings.ffmpeg_path)),
        "database": settings.database_url.split("///")[0],
        "mode": "mock" if getattr(providers.llm, "name", "").startswith("mock") else "real",
    }


@router.get("/agents")
async def agents() -> list[dict]:
    return list_agents()
