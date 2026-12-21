"""总编剧 Agent + 分集编剧 Agent。"""
from __future__ import annotations

from sqlalchemy import delete, select

from app.agents.base import BaseAgent, dump
from app.core.ids import short_id
from app.models import Episode, Script
from app.providers import mock_content as mock
from app.prompts.skills import EPISODE_WRITER, HEAD_WRITER
from app.services import memory
from app.services.task_engine import PermanentError, Step, TaskContext


class HeadWriterAgent(BaseAgent):
    role = "head_writer_agent"
    skill = HEAD_WRITER

    async def handle(self, ctx: TaskContext) -> dict:
        project = ctx.project
        count = project.episode_count
        ctx.log(f"生成 {count} 集故事大纲")

        existing = (await ctx.session.execute(
            select(Episode).where(Episode.project_id == project.id)
        )).scalars().all()
        user = self.base_prompt(ctx) + (
            f"\n现有剧集数：{len(existing)}\n请输出 JSON：{{episodes:["
            "{episode_id, episode_title, core_conflict, opening_hook, main_plot, "
            "character_development, climax, ending_hook, foreshadowing[], continuity_constraints[]}]}}\n"
            f"共 {count} 集，篇章结构：1-10 建立 / 11-20 升级 / 21-30 转折 / 31-40 备战 / 41-50 结局。"
        )
        data = await self.ask_json(ctx, user, lambda: {"episodes": mock.build_outline(project, count)},
                                   max_tokens=8000)
        episodes = data.get("episodes", [])
        if not episodes:
            raise PermanentError("总编剧未返回任何分集大纲")

        by_id = {e.id: e for e in existing}
        created = 0
        for item in episodes[:count]:
            ep_id = item.get("episode_id") or f"EP{len(by_id) + 1:03d}"
            idx = int("".join(ch for ch in ep_id if ch.isdigit()) or 0)
            ep = by_id.get(ep_id)
            if ep is None:
                ep = Episode(
                    id=ep_id, project_id=project.id, index=idx,
                    title=item.get("episode_title", ""), status="PENDING",
                    duration_target=project.episode_duration,
                )
                ctx.session.add(ep)
                created += 1
            ep.title = item.get("episode_title") or ep.title
            ep.outline = item
            ep.logline = item.get("main_plot", "")

        project.current_stage = "outline_done"
        project.config = {**(project.config or {}), "outline_done": True}
        ctx.log(f"大纲完成：新增 {created} 集")
        ctx.next(Step("character.design", agent_role="character_agent", category="default"))
        ctx.next(Step("scene.design", agent_role="scene_agent", category="default"))
        return {"episodes": len(episodes), "created": created}


class EpisodeWriterAgent(BaseAgent):
    role = "episode_writer_agent"
    skill = EPISODE_WRITER

    async def handle(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        if episode is None:
            raise PermanentError("缺少 episode_id")
        feedback = ctx.payload.get("feedback") or {}

        world = await memory.load_world(ctx.session, ctx.project_id)
        characters = await memory.load_characters(ctx.session, ctx.project_id)
        scenes = await memory.load_scenes(ctx.session, ctx.project_id)
        prev_state = await memory.load_prev_state(ctx.session, episode)
        outline = episode.outline or {}

        if not characters or not scenes:
            raise PermanentError("缺少角色或场景资产，请先完成角色设计与场景设计")

        ctx.log(f"创作 {episode.id} 剧本（第 {ctx.attempt} 次）")
        user = (
            self.base_prompt(ctx)
            + f"\n【世界观】{dump(world, 2500)}\n"
            + f"\n【角色】{dump(characters, 2000)}\n"
            + f"\n【可用场景】{dump(scenes, 1500)}\n"
            + f"\n【本集大纲】{dump(outline, 1500)}\n"
            + f"\n【前情状态】{dump(prev_state, 800)}\n"
            + (f"\n【上一轮审核意见，请针对性修改】{dump(feedback, 800)}\n" if feedback else "")
            + "\n请输出 JSON：{scenes:[{scene_id, asset_scene_id, location, time, characters[], "
              "actions, dialogue:[{speaker,line,emotion}], emotion, duration, shot_suggestion, audio_suggestion}], "
              "summary}\n总时长必须为 180 秒左右（±10s）。"
        )
        data = await self.ask_json(
            ctx, user,
            lambda: mock.build_script(ctx.project, _ep_dict(episode), characters, scenes, prev_state, feedback),
        )
        scenes_out = data.get("scenes", [])
        if not scenes_out:
            raise PermanentError("剧本未生成任何场景")

        # 版本化保存
        prev = (await ctx.session.execute(
            select(Script).where(Script.episode_id == episode.id).order_by(Script.version.desc())
        )).scalars().first()
        script = Script(
            id=short_id("SCRIPT", 12), project_id=ctx.project_id, episode_id=episode.id,
            version=(prev.version + 1) if prev else 1, status="DRAFT",
            scenes=scenes_out, meta={"summary": data.get("summary", ""),
                                     "total_duration": sum(s.get("duration", 0) for s in scenes_out),
                                     "attempt": ctx.attempt},
            created_by=self.role,
        )
        ctx.session.add(script)
        episode.status = "SCRIPT"
        episode.story_state = memory.build_story_state(episode.id, data, outline)
        ctx.log(f"剧本 v{script.version} 完成，共 {len(scenes_out)} 场")
        ctx.next(Step("episode.review_script", payload={"script_id": script.id},
                      episode_id=episode.id, agent_role="quality_agent", category="review",
                      idem=f"v{script.version}"))
        return {"script_id": script.id, "version": script.version, "scenes": len(scenes_out)}


def _ep_dict(ep: Episode) -> dict:
    return {"episode_id": ep.id, "index": ep.index, "title": ep.title,
            "duration_target": ep.duration_target, "outline": ep.outline}


head_writer = HeadWriterAgent()
episode_writer = EpisodeWriterAgent()
