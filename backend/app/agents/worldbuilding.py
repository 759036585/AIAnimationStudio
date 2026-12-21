"""世界观架构 Agent。"""
from __future__ import annotations

from sqlalchemy import select

from app.agents.base import BaseAgent, dump
from app.core.ids import short_id
from app.models import StoryBible
from app.providers import mock_content as mock
from app.prompts.skills import WORLD
from app.services.task_engine import Step, TaskContext


class WorldbuildingAgent(BaseAgent):
    role = "world_agent"
    skill = WORLD

    async def handle(self, ctx: TaskContext) -> dict:
        project = ctx.project
        ctx.log("开始构建世界观")

        user = self.base_prompt(ctx) + (
            "\n请输出 JSON：{title, logline, era, geography[], rules[], power_system{}, "
            "history[], themes[], protagonist}\n"
            "其中 geography/rules/history 的每一项必须带唯一 id。"
        )
        data = await self.ask_json(ctx, user, lambda: mock.build_world_bible(_Simple(project)))

        existing = (await ctx.session.execute(
            select(StoryBible).where(StoryBible.project_id == project.id).order_by(StoryBible.version.desc())
        )).scalars().first()

        if existing:
            existing.version += 1
            existing.world_bible = data
            existing.factions = {"items": _pick(data, "factions", [])}
            existing.timeline = {"items": data.get("history", [])}
            existing.relationships = {"items": data.get("characters_seed", [])}
            bible = existing
        else:
            bible = StoryBible(
                id=short_id("BIBLE", 12), project_id=project.id, version=1,
                status="APPROVED", world_bible=data,
                factions={"items": _pick(data, "factions", [])},
                timeline={"items": data.get("history", [])},
                relationships={"items": data.get("characters_seed", [])},
            )
            ctx.session.add(bible)

        project.current_stage = "world_done"
        project.config = {**(project.config or {}), "world_done": True}
        ctx.log(f"世界观已生成（v{bible.version}）")
        ctx.next(Step("outline.generate", agent_role="head_writer_agent", category="script"))
        return {"bible_id": bible.id, "version": bible.version, "keys": list(data.keys())}


def _pick(data: dict, key: str, default):
    return data.get(key, default)


class _Simple:
    """把 ORM 对象裁剪成 mock 生成器需要的最小视图。"""

    __slots__ = ("id", "name", "logline", "genre", "visual_style", "audience")

    def __init__(self, p) -> None:  # noqa: ANN001
        self.id = p.id
        self.name = p.name
        self.logline = p.logline
        self.genre = p.genre
        self.visual_style = p.visual_style
        self.audience = p.audience


agent = WorldbuildingAgent()
