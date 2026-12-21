"""总制片 Agent：全局调度、依赖编排、批量投递、风险汇总。"""
from __future__ import annotations

from sqlalchemy import func, select

from app.agents.base import BaseAgent
from app.models import AgentTask, Character, Episode, Project, Scene, Shot
from app.prompts.skills import PRODUCER
from app.services import cost as cost_svc
from app.services.task_engine import PermanentError, Step, TaskContext


class ProducerAgent(BaseAgent):
    role = "producer_agent"
    skill = PRODUCER

    async def handle(self, ctx: TaskContext) -> dict:
        t = ctx.task.task_type
        if t == "project.bootstrap":
            return await self.bootstrap(ctx)
        if t == "episode.run":
            return await self.run_episode(ctx)
        if t == "batch.run":
            return await self.run_batch(ctx)
        if t == "cost.report":
            from app.agents.cost_agent import agent as cost_agent
            return await cost_agent.handle(ctx)
        raise PermanentError(f"制片 Agent 不支持的任务：{t}")

    # ------------------------------------------------------------ 项目启动
    async def bootstrap(self, ctx: TaskContext) -> dict:
        project = ctx.project
        world = (await ctx.session.execute(
            select(func.count()).select_from(Character).where(Character.project_id == project.id)
        )).scalar_one()
        bible_done = bool((project.config or {}).get("world_done"))
        if not bible_done:
            ctx.log("启动全剧前期策划：世界观 → 50 集大纲 → 角色/场景资产")
            project.status = "RUNNING"
            project.current_stage = "worldbuilding"
            ctx.next(Step("world.build", agent_role="world_agent", category="script"))
            return {"stage": "world", "characters": world}

        episodes = (await ctx.session.execute(
            select(func.count()).select_from(Episode).where(Episode.project_id == project.id)
        )).scalar_one()
        project.status = "RUNNING"
        ctx.log(f"前期策划已完成（{episodes} 集大纲），跳过重复生成")
        return {"stage": "done", "episodes": episodes}

    # ------------------------------------------------------------ 单集启动
    async def run_episode(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        if episode is None:
            raise PermanentError("缺少 episode_id")
        if episode.status in ("COMPLETED",):
            ctx.log(f"{episode.id} 已完成，跳过")
            return {"skipped": True}

        chars = (await ctx.session.execute(
            select(func.count()).select_from(Character).where(Character.project_id == ctx.project_id)
        )).scalar_one()
        scenes = (await ctx.session.execute(
            select(func.count()).select_from(Scene).where(Scene.project_id == ctx.project_id)
        )).scalar_one()

        if chars == 0 or scenes == 0:
            ctx.log("缺少视觉资产，先补齐角色与场景设计")
            if chars == 0:
                ctx.next(Step("character.design", agent_role="character_agent"))
            if scenes == 0:
                ctx.next(Step("scene.design", agent_role="scene_agent"))
            waited = int(ctx.payload.get("waited", 0)) + 1
            if waited > 12:
                raise PermanentError("等待角色/场景资产超时，请先完成前期策划")
            ctx.next(Step("episode.run", episode_id=episode.id, agent_role="producer_agent",
                          payload={**ctx.payload, "waited": waited},
                          idem=f"wait{waited}", delay=25))
            return {"stage": "assets_pending", "waited": waited}

        if not (episode.outline or {}):
            raise PermanentError(f"{episode.id} 缺少剧情大纲")

        episode.status = "SCRIPT"
        ctx.log(f"{episode.id} 进入生产流水线")
        ctx.next(Step("episode.script", episode_id=episode.id,
                      agent_role="episode_writer_agent", category="script"))
        return {"stage": "script"}

    # ------------------------------------------------------------ 批量投递
    async def run_batch(self, ctx: TaskContext) -> dict:
        start = int(ctx.payload.get("start", 1))
        end = int(ctx.payload.get("end", start + 4))
        episodes = (await ctx.session.execute(
            select(Episode).where(Episode.project_id == ctx.project_id,
                                  Episode.index >= start, Episode.index <= end)
            .order_by(Episode.index)
        )).scalars().all()
        if not episodes:
            waited = int(ctx.payload.get("waited", 0)) + 1
            if waited <= 20:
                ctx.log(f"第 {start}-{end} 集尚未生成，{15}s 后重试（第 {waited} 次）")
                ctx.next(Step("batch.run", payload={**ctx.payload, "waited": waited},
                              agent_role="producer_agent", idem=f"wait{waited}", delay=15))
                return {"stage": "waiting_outline", "waited": waited}
            raise PermanentError(f"未找到 {start}-{end} 集，且等待超时")

        ctx.project.status = "RUNNING"
        ctx.log(f"批量投递第 {start}-{end} 集（{len(episodes)} 集）")
        for ep in episodes:
            ctx.next(Step("episode.run", episode_id=ep.id, agent_role="producer_agent"))
        return {"queued": [e.id for e in episodes]}


class ProducerStatus:
    """供 API 使用的制片状态汇总（不参与任务执行）。"""

    @staticmethod
    async def overview(session, project: Project) -> dict:  # noqa: ANN001
        eps = (await session.execute(
            select(Episode).where(Episode.project_id == project.id)
        )).scalars().all()
        shots = (await session.execute(
            select(func.count()).select_from(Shot).where(Shot.project_id == project.id)
        )).scalar_one()
        approved = (await session.execute(
            select(func.count()).select_from(Shot).where(Shot.project_id == project.id,
                                                        Shot.status == "APPROVED")
        )).scalar_one()
        tasks = (await session.execute(
            select(AgentTask.status, func.count()).where(AgentTask.project_id == project.id)
            .group_by(AgentTask.status)
        )).all()
        budget = await cost_svc.budget_status(session, project.id)
        by_status: dict[str, int] = {}
        for e in eps:
            by_status[e.status] = by_status.get(e.status, 0) + 1
        risks = []
        if budget.get("exhausted"):
            risks.append({"level": "critical", "message": "预算耗尽，生产已暂停"})
        elif budget.get("warning"):
            risks.append({"level": "warning", "message": "预算使用已超预警阈值"})
        failed = by_status.get("FAILED", 0)
        if failed:
            risks.append({"level": "warning", "message": f"{failed} 集生产失败，需人工介入"})
        return {
            "project_id": project.id, "name": project.name, "status": project.status,
            "current_stage": project.current_stage,
            "episodes_total": len(eps), "episodes_by_status": by_status,
            "shots_total": shots, "shots_approved": approved,
            "tasks_by_status": {k: v for k, v in tasks},
            "budget": budget, "risks": risks,
        }


agent = ProducerAgent()
producer_status = ProducerStatus()
