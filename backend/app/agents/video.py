"""视频生成 Agent：负责单镜头生产、策略化返工与资产归档。"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models import Shot
from app.providers.registry import providers
from app.prompts.skills import VIDEO
from app.services import storage
from app.services.task_engine import PermanentError, Step, TaskContext
from app.workflows.episode_workflow import maybe_start_render, update_progress


def build_prompt(shot: Shot, style: str, attempt: int) -> str:
    base = shot.visual_prompt or shot.action
    parts = [base, f"3D animation style: {style}", f"camera: {shot.shot_type}, {shot.camera_movement}"]
    if shot.character_ids:
        parts.append("keep character identity consistent with reference images: " + ", ".join(shot.character_ids))
    if attempt >= 2:
        # 第二次返工：增强参考约束、降低动作复杂度
        parts.append("STRICT character consistency, single focal subject, simple motion, moderate camera movement")
    if attempt >= 3:
        # 第三次返工：拆解镜头，只保留一个核心动作
        parts.append("one clear action only, static background, avoid multiple characters interacting")
    return " | ".join(p for p in parts if p)


class VideoAgent(BaseAgent):
    role = "video_agent"
    skill = VIDEO

    async def handle(self, ctx: TaskContext) -> dict:
        shot_id = ctx.task.shot_id
        shot = await ctx.session.get(Shot, shot_id) if shot_id else None
        if shot is None:
            raise PermanentError(f"镜头不存在：{shot_id}")
        if shot.status == "APPROVED":
            ctx.log("镜头已通过审核，跳过")
            await maybe_start_render(ctx, shot.episode_id)
            return {"skipped": True}

        shot.attempt += 1
        attempt = shot.attempt
        shot.status = "GENERATING"
        ctx.log(f"生成镜头 {shot.id} 第 {attempt} 次（{shot.duration}s）")

        prompt = build_prompt(shot, ctx.project.visual_style, attempt)
        await ctx.checkpoint()  # 同时把 GENERATING 状态落库，再进入长耗时生成
        result = await providers.video.generate(
            prompt=prompt,
            reference_images=shot.reference_assets,
            duration=shot.duration,
            aspect_ratio=ctx.project.aspect_ratio,
            out_name=f"{shot.id}_v{attempt}",
            action=shot.action,
            camera=shot.camera_movement,
            index=shot.index,
        )
        shot.video_uri = result.uri
        shot.provider = result.provider
        shot.model = result.model
        shot.generation_id = result.generation_id
        shot.cost = round(shot.cost + result.cost, 4)
        shot.status = "GENERATED"
        await ctx.spend("video", result.cost, f"{shot.id} 视频生成")

        await storage.register_asset(
            ctx.session, ctx.project_id, "shot", shot.id, "video", result.uri,
            self.role, ctx.task.id, approval_status="PENDING",
            meta={"provider": result.provider, "model": result.model,
                  "generation_id": result.generation_id, "prompt": prompt[:500]},
        )
        await update_progress(ctx, shot.episode_id)
        ctx.next(Step(
            "shot.review", episode_id=shot.episode_id, shot_id=shot.id,
            agent_role="quality_agent", category="review", idem=f"v{attempt}",
            payload={"attempt": attempt},
        ))
        return {"shot_id": shot.id, "attempt": attempt, "uri": result.uri, "cost": result.cost}


agent = VideoAgent()
