"""分镜导演 Agent。"""
from __future__ import annotations

from sqlalchemy import delete, select

from app.agents.base import BaseAgent, dump
from app.core.ids import shot_id as gen_shot_id
from app.models import Script, Shot
from app.providers import mock_content as mock
from app.prompts.skills import STORYBOARD
from app.services import memory
from app.services.task_engine import PermanentError, Step, TaskContext


class StoryboardAgent(BaseAgent):
    role = "storyboard_agent"
    skill = STORYBOARD

    async def handle(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        if episode is None:
            raise PermanentError("缺少 episode_id")

        script = (await ctx.session.execute(
            select(Script).where(Script.episode_id == episode.id).order_by(Script.version.desc())
        )).scalars().first()
        if script is None:
            raise PermanentError("缺少已审核剧本")

        characters = await memory.load_characters(ctx.session, ctx.project_id)
        scenes = await memory.load_scenes(ctx.session, ctx.project_id)
        target = episode.duration_target or ctx.project.episode_duration
        shots_target = int(ctx.payload.get("shots_target")
                           or (ctx.project.config or {}).get("shots_per_episode") or 24)
        # 单镜头超过 12s 模型难以稳定，按目标时长抬高镜头数下限
        shots_target = max(shots_target, -(-target // 12))

        ctx.log(f"拆解分镜：目标 {shots_target} 镜头 / {target}s")
        user = (
            self.base_prompt(ctx)
            + f"\n【剧本 v{script.version}】{dump(script.scenes, 4000)}\n"
            + f"\n【角色】{dump(characters, 1200)}\n【场景】{dump(scenes, 800)}\n"
            + f"\n请输出 JSON：{{shots:[{{shot_id, scene_id, character_ids[], duration, shot_type, "
              "camera_movement, action, dialogue, speaker, emotion, visual_prompt, audio_cue, "
              "transition, reference_assets[]}}]}\n"
            f"共 {shots_target} 个镜头，时长总和约 {target}s。"
        )
        data = await self.ask_json(
            ctx, user,
            lambda: {"shots": mock.build_storyboard(
                ctx.project, {"episode_id": episode.id, "duration_target": target},
                {"scenes": script.scenes}, shots_target, characters, scenes)},
            max_tokens=8000,
        )
        rows = data.get("shots", [])
        if not rows:
            raise PermanentError("分镜未生成任何镜头")

        # 重做分镜时清理旧镜头，保证幂等
        await ctx.session.execute(delete(Shot).where(Shot.episode_id == episode.id))

        total = 0.0
        for i, item in enumerate(rows, start=1):
            sid = gen_shot_id(episode.id, i)
            shot = Shot(
                id=sid, project_id=ctx.project_id, episode_id=episode.id, index=i,
                scene_id=item.get("scene_id", ""), character_ids=item.get("character_ids", []),
                duration=float(item.get("duration", 7.5)), shot_type=item.get("shot_type", "medium"),
                camera_movement=item.get("camera_movement", "static"),
                action=item.get("action", ""), dialogue=item.get("dialogue", ""),
                speaker=item.get("speaker", ""), emotion=item.get("emotion", ""),
                visual_prompt=item.get("visual_prompt", ""), audio_cue=item.get("audio_cue", ""),
                transition=item.get("transition", "cut"),
                reference_assets=item.get("reference_assets", []),
            )
            total += shot.duration
            ctx.session.add(shot)

        episode.status = "STORYBOARD"
        ctx.log(f"生成 {len(rows)} 个镜头，总时长 {total:.1f}s")
        ctx.next(Step("episode.review_storyboard", payload={"script_id": script.id},
                      episode_id=episode.id, agent_role="quality_agent", category="review",
                      idem=f"a{ctx.attempt}"))
        return {"shots": len(rows), "total_duration": round(total, 2)}


agent = StoryboardAgent()
