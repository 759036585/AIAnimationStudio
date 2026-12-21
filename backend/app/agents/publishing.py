"""发布运营 Agent：只生成素材包，不执行任何对外发布动作。"""
from __future__ import annotations

from app.agents.base import BaseAgent
from app.core.ids import short_id
from app.models import Episode, PublishPackage
from app.providers import mock_content as mock
from app.prompts.skills import PUBLISHING
from app.services.task_engine import PermanentError, TaskContext


class PublishingAgent(BaseAgent):
    role = "publishing_agent"
    skill = PUBLISHING

    async def handle(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        if episode is None:
            raise PermanentError("缺少 episode_id")
        outline = episode.outline or {}
        user = (
            self.base_prompt(ctx)
            + f"\n【本集】{episode.id} {episode.title}\n【大纲】{outline}\n"
            "\n请输出 JSON：{title, description, hashtags[], cover_text, schedule{platform, release_at, note}}"
        )
        ep_view = _Ep(episode)
        data = await self.ask_json(ctx, user, lambda: mock.build_publish(
            ctx.project, {"id": episode.id, "index": episode.index, "title": episode.title,
                          "logline": episode.logline}, outline))

        pkg = PublishPackage(
            id=short_id("PUB", 12), project_id=ctx.project_id, episode_id=episode.id,
            title=data.get("title", episode.title)[:190],
            description=data.get("description", "")[:2000],
            hashtags=data.get("hashtags", []), cover_text=data.get("cover_text", "")[:190],
            schedule=data.get("schedule", {"platform": "待定", "release_at": None,
                                           "note": "需人工确认授权"}),
        )
        ctx.session.add(pkg)
        ctx.log(f"发布素材包已生成：{pkg.title}")
        return {"package_id": pkg.id, "title": pkg.title}


class _Ep:
    def __init__(self, ep: Episode) -> None:
        self.id, self.index, self.title, self.logline = ep.id, ep.index, ep.title, ep.logline


agent = PublishingAgent()
