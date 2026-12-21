"""事件日志：所有 Agent 动作可追溯。"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ids import short_id
from app.models import EventLog


async def log_event(session: AsyncSession, project_id: str, scope: str, message: str,
                    level: str = "info", data: dict | None = None) -> None:
    session.add(EventLog(
        id=short_id("EVT", 12), project_id=project_id or "", scope=scope,
        message=message, level=level, data=data or {},
    ))
