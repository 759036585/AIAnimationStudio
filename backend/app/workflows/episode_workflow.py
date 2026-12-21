"""单集流水线：镜头完成度检查与渲染闸门。"""
from __future__ import annotations

from sqlalchemy import func, select

from app.models import Episode, RenderJob, Shot
from app.services.task_engine import Step, TaskContext


async def shot_stats(ctx: TaskContext, episode_id: str) -> dict:
    total = (await ctx.session.execute(
        select(func.count()).select_from(Shot).where(Shot.episode_id == episode_id)
    )).scalar_one()
    approved = (await ctx.session.execute(
        select(func.count()).select_from(Shot).where(Shot.episode_id == episode_id, Shot.status == "APPROVED")
    )).scalar_one()
    audio_ready = (await ctx.session.execute(
        select(func.count()).select_from(Shot).where(
            Shot.episode_id == episode_id,
            (Shot.audio_uri != "") | (Shot.dialogue == ""),
        )
    )).scalar_one()
    return {"total": total, "approved": approved, "audio_ready": audio_ready}


async def update_progress(ctx: TaskContext, episode_id: str) -> float:
    st = await shot_stats(ctx, episode_id)
    ep = await ctx.session.get(Episode, episode_id)
    if ep and st["total"]:
        ep.progress = round(0.15 + 0.75 * (st["approved"] / st["total"]), 4) if st["audio_ready"] >= st["total"] else round(
            0.15 + 0.4 * (st["approved"] / st["total"]), 4)
        return ep.progress
    return 0.0


async def maybe_start_render(ctx: TaskContext, episode_id: str) -> bool:
    """所有镜头视频通过 + 音频就绪后，触发一次渲染（幂等）。"""
    st = await shot_stats(ctx, episode_id)
    if st["total"] == 0 or st["approved"] < st["total"] or st["audio_ready"] < st["total"]:
        return False
    renders = (await ctx.session.execute(
        select(func.count()).select_from(RenderJob).where(RenderJob.episode_id == episode_id)
    )).scalar_one()
    ep = await ctx.session.get(Episode, episode_id)
    if ep:
        ep.status = "RENDERING"
    ctx.next(Step(
        "episode.render", episode_id=episode_id, agent_role="editor_agent",
        category="render", idem=f"r{renders}",
    ))
    return True
