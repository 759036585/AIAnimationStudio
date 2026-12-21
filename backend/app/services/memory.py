"""剧情记忆：全局（世界观）/ 篇章（大纲）/ 单集（状态）三层结构化存储。

向量检索只作为辅助；确定事实以数据库结构化字段为准，避免模型检索结果覆盖设定。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Character, Episode, Scene, StoryBible


async def load_world(session: AsyncSession, project_id: str) -> dict:
    bible = (await session.execute(
        select(StoryBible).where(StoryBible.project_id == project_id).order_by(StoryBible.version.desc())
    )).scalars().first()
    return bible.world_bible if bible else {}


async def load_characters(session: AsyncSession, project_id: str) -> list[dict]:
    rows = (await session.execute(
        select(Character).where(Character.project_id == project_id).order_by(Character.id)
    )).scalars().all()
    return [
        {"id": c.id, "name": c.name, "role": c.role, "profile": c.profile,
         "prompt": c.prompt, "voice_id": c.voice_id}
        for c in rows
    ]


async def load_scenes(session: AsyncSession, project_id: str) -> list[dict]:
    rows = (await session.execute(
        select(Scene).where(Scene.project_id == project_id).order_by(Scene.id)
    )).scalars().all()
    return [
        {"id": s.id, "name": s.name, "description": s.description,
         "lighting": s.lighting, "prompt": s.prompt}
        for s in rows
    ]


async def load_outline(session: AsyncSession, episode: Episode) -> dict:
    return episode.outline or {}


async def load_prev_state(session: AsyncSession, episode: Episode) -> dict:
    if episode.index <= 1:
        return {}
    prev = (await session.execute(
        select(Episode).where(Episode.project_id == episode.project_id,
                              Episode.index == episode.index - 1)
    )).scalar_one_or_none()
    return (prev.story_state or {}) if prev else {}


async def next_episode_summary(session: AsyncSession, episode: Episode) -> dict:
    nxt = (await session.execute(
        select(Episode).where(Episode.project_id == episode.project_id,
                              Episode.index == episode.index + 1)
    )).scalar_one_or_none()
    if not nxt:
        return {}
    return {"episode_id": nxt.id, "title": nxt.title, "summary": (nxt.outline or {}).get("opening_hook", "")}


def build_story_state(episode_id: str, script: dict, outline: dict) -> dict:
    events = []
    for sc in script.get("scenes", []):
        for d in sc.get("dialogue", [])[:1]:
            events.append(f"{d.get('speaker')}：「{d.get('line')[:28]}」")
    return {
        "episode_id": episode_id,
        "location": (script.get("scenes") or [{}])[-1].get("location", ""),
        "current_time": (script.get("scenes") or [{}])[-1].get("time", ""),
        "important_events": events[:5],
        "character_status": {},
        "relationships": {},
        "unresolved_hooks": outline.get("foreshadowing", []),
        "cliffhanger": outline.get("ending_hook", ""),
    }
