"""项目 / 总览 / 质量 / 成本 / 事件 相关接口。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.producer import producer_status
from app.core.database import get_session
from app.core.ids import short_id
from app.models import (
    AgentTask, Character, Episode, EventLog, ProductionCost, Project, QualityReport, Scene,
)
from app.schemas.api import BatchRequest, ProjectCreate, ProjectUpdate
from app.services import cost as cost_svc
from app.services.events import log_event
from app.services.task_engine import Step, engine, enqueue

from app.api.serializers import (
    character_out, cost_out, episode_out, event_out, project_out, quality_out, scene_out, task_out,
)

router = APIRouter(prefix="/projects", tags=["projects"])


async def _get_project(session: AsyncSession, project_id: str) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise HTTPException(404, f"项目不存在：{project_id}")
    return project


@router.post("")
async def create_project(body: ProjectCreate, session: AsyncSession = Depends(get_session)) -> dict:
    pid = short_id("PROJECT", 10)
    project = Project(
        id=pid, name=body.name, logline=body.logline, genre=body.genre, audience=body.audience,
        visual_style=body.visual_style, aspect_ratio=body.aspect_ratio,
        episode_count=body.episode_count, episode_duration=body.episode_duration,
        budget_total=body.budget_total, status="DRAFT", current_stage="init",
        config={"shots_per_episode": body.shots_per_episode},
    )
    session.add(project)
    await session.flush()
    await log_event(session, pid, "project", f"项目创建：{body.name}", data={"episode_count": body.episode_count})

    if body.auto_start:
        await enqueue(session, Step("project.bootstrap", project_id=pid, agent_role="producer_agent"))
        if body.initial_episodes > 0:
            await enqueue(session, Step(
                "batch.run", project_id=pid, agent_role="producer_agent",
                payload={"start": 1, "end": body.initial_episodes},
            ))
        engine.kick()
    return project_out(project)


@router.get("")
async def list_projects(session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.execute(select(Project).order_by(desc(Project.created_at)))).scalars().all()
    out = []
    for p in rows:
        total = (await session.execute(
            select(func.count()).select_from(Episode).where(Episode.project_id == p.id)
        )).scalar_one()
        done = (await session.execute(
            select(func.count()).select_from(Episode).where(Episode.project_id == p.id,
                                                           Episode.status == "COMPLETED")
        )).scalar_one()
        item = project_out(p)
        item["episodes_created"] = total
        item["episodes_completed"] = done
        out.append(item)
    return out


@router.get("/{project_id}")
async def get_project(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    return project_out(await _get_project(session, project_id))


@router.patch("/{project_id}")
async def update_project(project_id: str, body: ProjectUpdate,
                         session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(project, field, value)
    return project_out(project)


@router.get("/{project_id}/overview")
async def overview(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    data = await producer_status.overview(session, project)

    episodes = (await session.execute(
        select(Episode).where(Episode.project_id == project_id).order_by(Episode.index)
    )).scalars().all()
    data["episodes"] = [episode_out(e, brief=True) for e in episodes]

    rows = (await session.execute(
        select(ProductionCost.category, func.sum(ProductionCost.amount))
        .where(ProductionCost.project_id == project_id).group_by(ProductionCost.category)
    )).all()
    data["cost_by_category"] = {c: round(a or 0, 4) for c, a in rows}

    recent = (await session.execute(
        select(AgentTask).where(AgentTask.project_id == project_id)
        .order_by(desc(AgentTask.updated_at)).limit(12)
    )).scalars().all()
    data["recent_tasks"] = [task_out(t) for t in recent]

    errs = (await session.execute(
        select(EventLog).where(EventLog.project_id == project_id, EventLog.level.in_(["warning", "error"]))
        .order_by(desc(EventLog.created_at)).limit(8)
    )).scalars().all()
    data["recent_errors"] = [event_out(e) for e in errs]
    return data


@router.post("/{project_id}/bootstrap")
async def bootstrap(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    if not project.config.get("world_done"):
        task = await enqueue(session, Step("project.bootstrap", project_id=project_id,
                                           agent_role="producer_agent"))
        engine.kick()
        return {"ok": True, "task_id": task.id, "message": "已启动前期策划"}
    if not project.config.get("outline_done"):
        task = await enqueue(session, Step("world.build", project_id=project_id, agent_role="world_agent"))
        engine.kick()
        return {"ok": True, "task_id": task.id, "message": "已重新投递世界观任务"}
    task = await enqueue(session, Step("character.design", project_id=project_id, agent_role="character_agent"))
    engine.kick()
    return {"ok": True, "task_id": task.id, "message": "前期已完成，重新投递资产任务"}


@router.post("/{project_id}/pause")
async def pause(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    project.status = "PAUSED"
    await log_event(session, project_id, "project", "项目已暂停")
    return {"ok": True, "status": "PAUSED"}


@router.post("/{project_id}/resume")
async def resume(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    project.status = "RUNNING"
    await log_event(session, project_id, "project", "项目已恢复")
    engine.kick()
    return {"ok": True, "status": "RUNNING"}


@router.post("/{project_id}/batch")
async def batch(project_id: str, body: BatchRequest, session: AsyncSession = Depends(get_session)) -> dict:
    await _get_project(session, project_id)
    if body.end < body.start:
        raise HTTPException(400, "end 必须大于等于 start")
    step = Step("batch.run", project_id=project_id, agent_role="producer_agent",
                payload={"start": body.start, "end": body.end},
                idem=f"{body.start}-{body.end}-{int(time.time())}")
    task = await enqueue(session, step)
    engine.kick()
    return {"ok": True, "task_id": task.id, "range": [body.start, body.end]}


@router.get("/{project_id}/episodes")
async def list_episodes(project_id: str, session: AsyncSession = Depends(get_session)) -> list[dict]:
    await _get_project(session, project_id)
    rows = (await session.execute(
        select(Episode).where(Episode.project_id == project_id).order_by(Episode.index)
    )).scalars().all()
    return [episode_out(e) for e in rows]


@router.get("/{project_id}/characters")
async def list_characters(project_id: str, session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.execute(
        select(Character).where(Character.project_id == project_id).order_by(Character.id)
    )).scalars().all()
    return [character_out(c) for c in rows]


@router.get("/{project_id}/scenes")
async def list_scenes(project_id: str, session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.execute(
        select(Scene).where(Scene.project_id == project_id).order_by(Scene.id)
    )).scalars().all()
    return [scene_out(s) for s in rows]


@router.get("/{project_id}/tasks")
async def list_tasks(project_id: str, status: str | None = None, episode_id: str | None = None,
                     task_type: str | None = None, limit: int = Query(100, le=500),
                     session: AsyncSession = Depends(get_session)) -> list[dict]:
    stmt = select(AgentTask).where(AgentTask.project_id == project_id)
    if status:
        stmt = stmt.where(AgentTask.status == status)
    if episode_id:
        stmt = stmt.where(AgentTask.episode_id == episode_id)
    if task_type:
        stmt = stmt.where(AgentTask.task_type == task_type)
    rows = (await session.execute(stmt.order_by(desc(AgentTask.created_at)).limit(limit))).scalars().all()
    return [task_out(t) for t in rows]


@router.get("/{project_id}/costs")
async def list_costs(project_id: str, limit: int = Query(200, le=1000),
                     session: AsyncSession = Depends(get_session)) -> dict:
    project = await _get_project(session, project_id)
    rows = (await session.execute(
        select(ProductionCost).where(ProductionCost.project_id == project_id)
        .order_by(desc(ProductionCost.created_at)).limit(limit)
    )).scalars().all()
    by_cat = (await session.execute(
        select(ProductionCost.category, func.sum(ProductionCost.amount))
        .where(ProductionCost.project_id == project_id).group_by(ProductionCost.category)
    )).all()
    by_ep = (await session.execute(
        select(ProductionCost.episode_id, func.sum(ProductionCost.amount))
        .where(ProductionCost.project_id == project_id).group_by(ProductionCost.episode_id)
    )).all()
    return {
        "budget": await cost_svc.budget_status(session, project_id),
        "by_category": {c: round(a or 0, 4) for c, a in by_cat},
        "by_episode": {e or "project": round(a or 0, 4) for e, a in by_ep},
        "items": [cost_out(c) for c in rows],
        "episode_duration": project.episode_duration,
    }


@router.get("/{project_id}/quality")
async def list_quality(project_id: str, episode_id: str | None = None,
                       limit: int = Query(200, le=1000),
                       session: AsyncSession = Depends(get_session)) -> list[dict]:
    stmt = select(QualityReport).where(QualityReport.project_id == project_id)
    if episode_id:
        stmt = stmt.where(QualityReport.episode_id == episode_id)
    rows = (await session.execute(
        stmt.order_by(desc(QualityReport.created_at)).limit(limit)
    )).scalars().all()
    return [quality_out(r) for r in rows]


@router.get("/{project_id}/events")
async def list_events(project_id: str, limit: int = Query(200, le=1000),
                      session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.execute(
        select(EventLog).where(EventLog.project_id == project_id)
        .order_by(desc(EventLog.created_at)).limit(limit)
    )).scalars().all()
    return [event_out(e) for e in rows]
