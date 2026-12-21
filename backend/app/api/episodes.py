"""单集详情 / 剧本 / 镜头 / 重跑 接口。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import (
    episode_out, publish_out, quality_out, render_out, script_out, shot_out,
)
from app.core.database import get_session
from app.models import Episode, PublishPackage, QualityReport, RenderJob, Script, Shot
from app.services.task_engine import Step, engine, enqueue

router = APIRouter(prefix="/episodes", tags=["episodes"])


async def _get_episode(session: AsyncSession, episode_id: str) -> Episode:
    ep = await session.get(Episode, episode_id)
    if ep is None:
        raise HTTPException(404, f"剧集不存在：{episode_id}")
    return ep


@router.get("/{episode_id}")
async def episode_detail(episode_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    ep = await _get_episode(session, episode_id)
    scripts = (await session.execute(
        select(Script).where(Script.episode_id == episode_id).order_by(desc(Script.version))
    )).scalars().all()
    shots = (await session.execute(
        select(Shot).where(Shot.episode_id == episode_id).order_by(Shot.index)
    )).scalars().all()
    reports = (await session.execute(
        select(QualityReport).where(QualityReport.episode_id == episode_id)
        .order_by(desc(QualityReport.created_at)).limit(40)
    )).scalars().all()
    render = (await session.execute(
        select(RenderJob).where(RenderJob.episode_id == episode_id)
        .order_by(desc(RenderJob.created_at))
    )).scalars().first()
    publish = (await session.execute(
        select(PublishPackage).where(PublishPackage.episode_id == episode_id)
        .order_by(desc(PublishPackage.created_at))
    )).scalars().first()

    return {
        "episode": episode_out(ep),
        "scripts": [script_out(s) for s in scripts],
        "shots": [shot_out(s) for s in shots],
        "reports": [quality_out(r) for r in reports],
        "render": render_out(render) if render else None,
        "publish": publish_out(publish) if publish else None,
        "stats": {
            "shots": len(shots),
            "approved": sum(1 for s in shots if s.status == "APPROVED"),
            "duration": round(sum(s.duration for s in shots), 2),
            "cost": round(sum(s.cost for s in shots), 4),
            "failed": sum(1 for s in shots if s.status == "FAILED"),
        },
    }


@router.get("/{episode_id}/shots")
async def episode_shots(episode_id: str, session: AsyncSession = Depends(get_session)) -> list[dict]:
    await _get_episode(session, episode_id)
    rows = (await session.execute(
        select(Shot).where(Shot.episode_id == episode_id).order_by(Shot.index)
    )).scalars().all()
    return [shot_out(s) for s in rows]


@router.post("/{episode_id}/run")
async def run_episode(episode_id: str, force: bool = False,
                      session: AsyncSession = Depends(get_session)) -> dict:
    ep = await _get_episode(session, episode_id)
    if ep.status == "COMPLETED" and not force:
        raise HTTPException(400, "该集已完成，如需重跑请带上 force=true")
    idem = f"manual{int(time.time())}" if force else ""
    task = await enqueue(session, Step("episode.run", episode_id=episode_id,
                                       project_id=ep.project_id, agent_role="producer_agent", idem=idem))
    engine.kick()
    return {"ok": True, "task_id": task.id}


@router.post("/{episode_id}/render")
async def rerender(episode_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    ep = await _get_episode(session, episode_id)
    task = await enqueue(session, Step("episode.render", episode_id=episode_id,
                                       project_id=ep.project_id, agent_role="editor_agent",
                                       category="render", idem=f"manual{int(time.time())}"))
    engine.kick()
    return {"ok": True, "task_id": task.id}


@router.post("/{episode_id}/review")
async def rereview(episode_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    ep = await _get_episode(session, episode_id)
    task = await enqueue(session, Step("episode.review", episode_id=episode_id,
                                       project_id=ep.project_id, agent_role="quality_agent",
                                       category="review", idem=f"manual{int(time.time())}"))
    engine.kick()
    return {"ok": True, "task_id": task.id}
