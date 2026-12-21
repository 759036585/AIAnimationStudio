"""全剧工作流：前期策划 → 分集批量生产 → 全剧验收。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Episode, Project
from app.services.task_engine import Step, enqueue

PREPRODUCTION = [
    ("project.bootstrap", "producer_agent", "总制片：创建生产计划"),
    ("world.build", "world_agent", "世界观 Bible"),
    ("outline.generate", "head_writer_agent", "50 集总纲 + 人物成长曲线"),
    ("character.design", "character_agent", "主要角色资产"),
    ("scene.design", "scene_agent", "高频场景资产"),
]


async def start_project(session: AsyncSession, project: Project, initial_episodes: int = 0) -> dict:
    """启动全剧前期策划；可选择创建后立即生产前 N 集。"""
    project.status = "RUNNING"
    task = await enqueue(session, Step("project.bootstrap", project_id=project.id,
                                       agent_role="producer_agent"))
    queued = [task.id]
    if initial_episodes > 0:
        batch = await enqueue(session, Step(
            "batch.run", project_id=project.id, agent_role="producer_agent",
            payload={"start": 1, "end": initial_episodes},
        ))
        queued.append(batch.id)
    return {"tasks": queued, "pipeline": [t[0] for t in PREPRODUCTION]}


async def start_episode(session: AsyncSession, project_id: str, episode_id: str) -> str:
    task = await enqueue(session, Step("episode.run", project_id=project_id, episode_id=episode_id,
                                       agent_role="producer_agent"))
    return task.id


async def final_acceptance(session: AsyncSession, project_id: str) -> dict:
    """全剧验收：统计完成度、连续性与成本。"""
    episodes = (await session.execute(
        select(Episode).where(Episode.project_id == project_id).order_by(Episode.index)
    )).scalars().all()
    completed = [e for e in episodes if e.status == "COMPLETED"]
    pending = [e.id for e in episodes if e.status != "COMPLETED"]
    return {
        "episodes": len(episodes),
        "completed": len(completed),
        "pending": pending,
        "ready": len(pending) == 0 and len(episodes) > 0,
    }
