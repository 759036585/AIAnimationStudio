"""任务中心：全局任务查询、重试、取消。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import task_out
from app.core.database import get_session
from app.models import AgentTask
from app.services.task_engine import engine

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("")
async def list_tasks(status: str | None = None, agent_role: str | None = None,
                     limit: int = Query(100, le=500),
                     session: AsyncSession = Depends(get_session)) -> list[dict]:
    stmt = select(AgentTask)
    if status:
        stmt = stmt.where(AgentTask.status == status)
    if agent_role:
        stmt = stmt.where(AgentTask.agent_role == agent_role)
    rows = (await session.execute(stmt.order_by(desc(AgentTask.created_at)).limit(limit))).scalars().all()
    return [task_out(t) for t in rows]


@router.get("/{task_id}")
async def task_detail(task_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    task = await session.get(AgentTask, task_id)
    if task is None:
        raise HTTPException(404, "任务不存在")
    return task_out(task)


@router.post("/{task_id}/retry")
async def retry(task_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    task = await session.get(AgentTask, task_id)
    if task is None:
        raise HTTPException(404, "任务不存在")
    if task.status not in ("FAILED", "MANUAL_REVIEW", "CANCELLED"):
        raise HTTPException(400, f"当前状态 {task.status} 不允许重试")
    task.status = "PENDING"
    task.attempt = 0
    task.error = ""
    task.available_at = None
    engine.kick()
    return {"ok": True, "task": task_out(task)}


@router.post("/{task_id}/cancel")
async def cancel(task_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    task = await session.get(AgentTask, task_id)
    if task is None:
        raise HTTPException(404, "任务不存在")
    if task.status in ("COMPLETED", "APPROVED"):
        raise HTTPException(400, "已完成任务不可取消")
    task.status = "CANCELLED"
    return {"ok": True}


@router.get("/engine/status")
async def engine_status() -> dict:
    return {"running": engine.running, "inflight": len(engine._inflight)}  # noqa: SLF001
