"""成本管理 Agent。"""
from __future__ import annotations

from sqlalchemy import func, select

from app.agents.base import BaseAgent
from app.models import Character, Episode, ProductionCost, Shot
from app.prompts.skills import COST
from app.services.cost import budget_status
from app.services.task_engine import TaskContext


class CostAgent(BaseAgent):
    role = "cost_agent"
    skill = COST

    async def handle(self, ctx: TaskContext) -> dict:
        project_id = ctx.project_id
        rows = (await ctx.session.execute(
            select(ProductionCost.category, func.sum(ProductionCost.amount))
            .where(ProductionCost.project_id == project_id)
            .group_by(ProductionCost.category)
        )).all()
        by_category = {c: round(a or 0, 4) for c, a in rows}
        total = round(sum(by_category.values()), 4)
        status = await budget_status(ctx.session, project_id)

        episodes = (await ctx.session.execute(
            select(Episode).where(Episode.project_id == project_id)
        )).scalars().all()
        done = [e for e in episodes if e.status == "COMPLETED"]
        per_episode = round(total / len(episodes), 4) if episodes else 0.0
        est_total = round(per_episode * len(episodes), 2)

        shots = (await ctx.session.execute(
            select(func.count()).select_from(Shot).where(Shot.project_id == project_id)
        )).scalar_one()
        warnings = []
        if status.get("warning"):
            warnings.append(f"预算已使用 {status['ratio'] * 100:.1f}%，超过预警阈值")
        if status.get("exhausted"):
            warnings.append("预算已耗尽，项目已暂停新任务")

        return {
            "project_budget": status.get("project_budget", 0),
            "spent": total,
            "remaining": status.get("remaining", 0),
            "by_category": by_category,
            "episodes_total": len(episodes),
            "episodes_completed": len(done),
            "cost_per_episode_estimate": per_episode,
            "projected_total": est_total,
            "shots_generated": shots,
            "warnings": warnings,
        }


agent = CostAgent()
