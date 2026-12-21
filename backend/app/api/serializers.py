"""ORM → 前端 JSON 的序列化。"""
from __future__ import annotations

from app.models import (
    AgentTask, Character, Episode, EventLog, ProductionCost, Project, PublishPackage,
    QualityReport, RenderJob, Scene, Script, Shot,
)


def _dt(v):  # noqa: ANN001
    return v.isoformat() if v else None


def project_out(p: Project) -> dict:
    return {
        "id": p.id, "name": p.name, "logline": p.logline, "genre": p.genre,
        "audience": p.audience, "visual_style": p.visual_style, "aspect_ratio": p.aspect_ratio,
        "episode_count": p.episode_count, "episode_duration": p.episode_duration,
        "status": p.status, "current_stage": p.current_stage,
        "budget_total": p.budget_total, "budget_spent": round(p.budget_spent, 2),
        "budget_warn_ratio": p.budget_warn_ratio,
        "config": p.config, "risk_report": p.risk_report,
        "created_at": _dt(p.created_at), "updated_at": _dt(p.updated_at),
    }


def episode_out(e: Episode, brief: bool = False) -> dict:
    base = {
        "id": e.id, "project_id": e.project_id, "index": e.index, "title": e.title,
        "logline": e.logline if not brief else (e.logline or "")[:80],
        "status": e.status, "duration_target": e.duration_target, "progress": round(e.progress, 3),
        "final_video_uri": e.final_video_uri, "subtitle_uri": e.subtitle_uri,
        "cover_uri": e.cover_uri, "updated_at": _dt(e.updated_at),
    }
    if not brief:
        base["outline"] = e.outline
        base["story_state"] = e.story_state
    return base


def script_out(s: Script) -> dict:
    return {
        "id": s.id, "episode_id": s.episode_id, "version": s.version, "status": s.status,
        "scenes": s.scenes, "meta": s.meta, "review": s.review,
        "created_by": s.created_by, "created_at": _dt(s.created_at),
    }


def character_out(c: Character) -> dict:
    return {
        "id": c.id, "name": c.name, "role": c.role, "profile": c.profile,
        "prompt": c.prompt, "negative_prompt": c.negative_prompt, "voice_id": c.voice_id,
        "ref_image_uri": c.ref_image_uri, "status": c.status, "version": c.version, "locked": c.locked,
    }


def scene_out(s: Scene) -> dict:
    return {
        "id": s.id, "name": s.name, "description": s.description, "prompt": s.prompt,
        "lighting": s.lighting, "props": s.props, "ref_image_uri": s.ref_image_uri,
        "status": s.status, "version": s.version,
    }


def shot_out(s: Shot) -> dict:
    return {
        "id": s.id, "episode_id": s.episode_id, "index": s.index, "scene_id": s.scene_id,
        "character_ids": s.character_ids, "duration": s.duration, "shot_type": s.shot_type,
        "camera_movement": s.camera_movement, "action": s.action, "dialogue": s.dialogue,
        "speaker": s.speaker, "emotion": s.emotion, "visual_prompt": s.visual_prompt,
        "audio_cue": s.audio_cue, "transition": s.transition, "reference_assets": s.reference_assets,
        "status": s.status, "video_uri": s.video_uri, "audio_uri": s.audio_uri,
        "provider": s.provider, "model": s.model, "generation_id": s.generation_id,
        "attempt": s.attempt, "cost": round(s.cost, 4), "review": s.review,
    }


def task_out(t: AgentTask) -> dict:
    return {
        "id": t.id, "project_id": t.project_id, "episode_id": t.episode_id, "shot_id": t.shot_id,
        "agent_role": t.agent_role, "task_type": t.task_type, "category": t.category,
        "status": t.status, "attempt": t.attempt, "max_attempts": t.max_attempts,
        "payload": t.payload, "result": t.result, "error": t.error, "logs": t.logs,
        "cost": round(t.cost, 4), "idempotency_key": t.idempotency_key,
        "created_at": _dt(t.created_at), "started_at": _dt(t.started_at), "finished_at": _dt(t.finished_at),
    }


def quality_out(r: QualityReport) -> dict:
    return {
        "id": r.id, "episode_id": r.episode_id, "target_type": r.target_type,
        "target_id": r.target_id, "score": r.score, "status": r.status, "issues": r.issues,
        "reviewer": r.reviewer, "created_at": _dt(r.created_at),
    }


def cost_out(c: ProductionCost) -> dict:
    return {
        "id": c.id, "episode_id": c.episode_id, "category": c.category, "amount": c.amount,
        "note": c.note, "task_id": c.task_id, "created_at": _dt(c.created_at),
    }


def event_out(e: EventLog) -> dict:
    return {"id": e.id, "level": e.level, "scope": e.scope, "message": e.message,
            "data": e.data, "created_at": _dt(e.created_at)}


def render_out(r: RenderJob) -> dict:
    return {"id": r.id, "episode_id": r.episode_id, "status": r.status, "output_uri": r.output_uri,
            "subtitle_uri": r.subtitle_uri, "cover_uri": r.cover_uri, "report": r.report,
            "created_at": _dt(r.created_at)}


def publish_out(p: PublishPackage) -> dict:
    return {"id": p.id, "episode_id": p.episode_id, "title": p.title, "description": p.description,
            "hashtags": p.hashtags, "cover_text": p.cover_text, "schedule": p.schedule}
