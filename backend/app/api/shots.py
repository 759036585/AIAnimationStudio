"""镜头级操作：重新生成、人工通过、编辑。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import shot_out
from app.core.database import get_session
from app.models import Shot
from app.schemas.api import RegenerateRequest
from app.services.task_engine import Step, engine, enqueue
from app.workflows.episode_workflow import maybe_start_render, update_progress
from app.services.task_engine import TaskContext

router = APIRouter(prefix="/shots", tags=["shots"])


@router.post("/{shot_id}/regenerate")
async def regenerate(shot_id: str, body: RegenerateRequest,
                     session: AsyncSession = Depends(get_session)) -> dict:
    shot = await session.get(Shot, shot_id)
    if shot is None:
        raise HTTPException(404, f"镜头不存在：{shot_id}")
    shot.status = "REWORK"
    if body.strategy == "strengthen_ref":
        shot.attempt = max(shot.attempt, 1)
    elif body.strategy == "simplify_motion":
        shot.attempt = max(shot.attempt, 2)
    if body.reason:
        shot.review = {**(shot.review or {}), "manual_reason": body.reason}
    await enqueue(session, Step("shot.video", shot_id=shot.id, episode_id=shot.episode_id,
                                project_id=shot.project_id, agent_role="video_agent",
                                category="video", idem=f"manual{int(time.time())}"))
    engine.kick()
    return {"ok": True, "shot_id": shot.id}


@router.post("/{shot_id}/approve")
async def approve(shot_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    shot = await session.get(Shot, shot_id)
    if shot is None:
        raise HTTPException(404, f"镜头不存在：{shot_id}")
    if not shot.video_uri:
        raise HTTPException(400, "镜头尚未生成视频，无法人工通过")
    shot.status = "APPROVED"
    ctx = TaskContext(session, type("T", (), {"project_id": shot.project_id, "episode_id": shot.episode_id,
                                              "shot_id": shot.id, "payload": {}, "id": "manual",
                                              "attempt": 1})(), None, None)
    await maybe_start_render(ctx, shot.episode_id)
    return {"ok": True, "shot": shot_out(shot)}


@router.patch("/{shot_id}")
async def update_shot(shot_id: str, body: dict, session: AsyncSession = Depends(get_session)) -> dict:
    shot = await session.get(Shot, shot_id)
    if shot is None:
        raise HTTPException(404, f"镜头不存在：{shot_id}")
    allowed = {"action", "dialogue", "visual_prompt", "camera_movement", "shot_type",
               "duration", "emotion", "audio_cue", "transition", "scene_id", "character_ids"}
    for k, v in body.items():
        if k in allowed:
            setattr(shot, k, v)
    return {"ok": True, "shot": shot_out(shot)}


@router.get("/{shot_id}")
async def shot_detail(shot_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    shot = await session.get(Shot, shot_id)
    if shot is None:
        raise HTTPException(404, f"镜头不存在：{shot_id}")
    return shot_out(shot)
