"""配音音频 Agent：固定音色、情绪语气、与镜头时长对齐。"""
from __future__ import annotations

from sqlalchemy import select

from app.agents.base import BaseAgent
from app.models import Character, Shot
from app.providers.registry import providers
from app.prompts.skills import AUDIO
from app.services import storage
from app.services.task_engine import PermanentError, TaskContext
from app.workflows.episode_workflow import maybe_start_render, update_progress


class AudioAgent(BaseAgent):
    role = "audio_agent"
    skill = AUDIO

    async def handle(self, ctx: TaskContext) -> dict:
        shot = await ctx.session.get(Shot, ctx.task.shot_id) if ctx.task.shot_id else None
        if shot is None:
            raise PermanentError(f"镜头不存在：{ctx.task.shot_id}")

        # 无对白镜头：只保留音效提示，不消耗 TTS
        if not shot.dialogue.strip():
            shot.audio_uri = ""
            ctx.log(f"{shot.id} 无对白，跳过 TTS（音效提示：{shot.audio_cue}）")
            await maybe_start_render(ctx, shot.episode_id)
            return {"skipped": True, "audio_cue": shot.audio_cue}

        character = None
        if shot.speaker:
            character = (await ctx.session.execute(
                select(Character).where(Character.id == shot.speaker)
            )).scalar_one_or_none()

        voice_id = (character.voice_id if character else "") or "zh_narrator"
        ctx.log(f"{shot.id} 配音：{shot.dialogue[:24]}…")
        await ctx.checkpoint()  # TTS IO 前释放写锁
        result = await providers.audio.synthesize(
            text=shot.dialogue, voice_id=voice_id, emotion=shot.emotion,
            duration=shot.duration, out_name=f"{shot.id}_audio",
        )
        shot.audio_uri = result.uri
        await ctx.spend("audio", result.cost, f"{shot.id} 配音")
        await storage.register_asset(
            ctx.session, ctx.project_id, "shot", shot.id, "audio", result.uri,
            self.role, ctx.task.id, approval_status="APPROVED",
            meta={"voice_id": voice_id, "provider": result.provider,
                  "duration": result.duration, "emotion": shot.emotion},
        )
        await update_progress(ctx, shot.episode_id)
        await maybe_start_render(ctx, shot.episode_id)
        return {"shot_id": shot.id, "voice_id": voice_id, "duration": result.duration}


agent = AudioAgent()
