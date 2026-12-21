"""成本中心：每次模型调用都落一条记录，并原子累加项目预算消耗。"""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ids import short_id
from app.models import Project, ProductionCost


async def record_cost(session: AsyncSession, project_id: str, category: str, amount: float,
                      episode_id: str = "", task_id: str = "", note: str = "") -> float:
    if amount <= 0:
        return 0.0
    session.add(ProductionCost(
        id=short_id("COST", 12), project_id=project_id, episode_id=episode_id or "",
        task_id=task_id or "", category=category, amount=round(amount, 4), note=note[:300],
    ))
    await session.execute(
        update(Project).where(Project.id == project_id).values(
            budget_spent=Project.budget_spent + round(amount, 4)
        )
    )
    return amount


async def budget_status(session: AsyncSession, project_id: str) -> dict:
    project = (await session.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        return {}
    total = project.budget_total or 0
    spent = project.budget_spent or 0
    ratio = (spent / total) if total else 0
    return {
        "project_budget": round(total, 4),
        "spent": round(spent, 4),
        "remaining": round(max(0.0, total - spent), 4),
        "ratio": round(ratio, 4),
        "exhausted": total > 0 and spent >= total,
        "warning": ratio >= project.budget_warn_ratio,
        "warn_ratio": project.budget_warn_ratio,
    }
