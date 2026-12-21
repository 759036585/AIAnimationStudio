"""任务引擎：带状态机、幂等、指数退避重试、分类并发、预算闸门与检查点恢复。

设计要点
- 任务状态持久化在 agent_tasks 表，服务重启后自动恢复。
- 调度器轮询数据库（2s）领取到期任务，天然支持多进程与断点恢复。
- 领取使用条件 UPDATE，避免同一任务被重复执行。
- 单任务失败按 2^(attempt-1) 退避重试；超过上限进入 FAILED / MANUAL_REVIEW。
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Coroutine

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import session_scope
from app.core.ids import task_id as gen_task_id
from app.models import AgentTask, Episode, Project, utcnow
from app.services.cost import record_cost
from app.services.events import log_event

logger = logging.getLogger("engine")

Handler = Callable[["TaskContext"], Coroutine[Any, Any, dict]]


class PermanentError(RuntimeError):
    """不可重试错误（如参数缺失、资产不存在）。"""


@dataclass
class Step:
    task_type: str
    payload: dict = field(default_factory=dict)
    project_id: str = ""
    episode_id: str = ""
    shot_id: str = ""
    category: str = "default"
    agent_role: str = ""
    idem: str = ""
    delay: float = 0.0
    max_attempts: int | None = None


class TaskContext:
    """Agent 执行上下文：只允许通过它读写数据库与登记产出。"""

    def __init__(self, session: AsyncSession, task: AgentTask, project: Project, episode: Episode | None):
        self.session = session
        self.task = task
        self.project = project
        self.episode = episode
        self.steps: list[Step] = []
        self.logs: list[str] = []
        self.issues: list[dict] = []
        self.cost_total: float = 0.0

    # ---- 便捷访问 ----
    @property
    def project_id(self) -> str:
        return self.task.project_id

    @property
    def payload(self) -> dict:
        return self.task.payload or {}

    @property
    def attempt(self) -> int:
        return self.task.attempt

    def log(self, message: str) -> None:
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.logs.append(f"[{stamp}] {message}")

    def issue(self, shot_id: str, issue_type: str, severity: str, description: str,
              evidence: str = "", suggested_fix: str = "") -> None:
        self.issues.append({
            "shot_id": shot_id, "issue_type": issue_type, "severity": severity,
            "description": description, "evidence": evidence, "suggested_fix": suggested_fix,
        })

    def next(self, step: Step) -> None:
        step.project_id = step.project_id or self.project_id
        self.steps.append(step)

    async def spend(self, category: str, amount: float, note: str = "") -> None:
        if amount <= 0:
            return
        self.cost_total += amount
        await record_cost(self.session, self.project_id, category, amount,
                          episode_id=self.task.episode_id, task_id=self.task.id, note=note)


# --------------------------------------------------------------------------- 入队
def build_idem(task_type: str, project_id: str, episode_id: str, shot_id: str, idem: str) -> str:
    return f"{task_type}|{project_id}|{episode_id}|{shot_id}|{idem}"


async def enqueue(session: AsyncSession, step: Step, priority: int = 5) -> AgentTask:
    key = build_idem(step.task_type, step.project_id, step.episode_id, step.shot_id, step.idem)
    existing = (await session.execute(
        select(AgentTask).where(AgentTask.idempotency_key == key)
    )).scalar_one_or_none()
    if existing:
        return existing

    available = datetime.now(timezone.utc) + timedelta(seconds=step.delay) if step.delay else None
    task = AgentTask(
        id=gen_task_id(),
        project_id=step.project_id,
        episode_id=step.episode_id,
        shot_id=step.shot_id,
        agent_role=step.agent_role,
        task_type=step.task_type,
        category=step.category,
        payload=step.payload or {},
        status="PENDING",
        attempt=0,
        max_attempts=step.max_attempts or settings.max_task_attempts,
        priority=priority,
        idempotency_key=key,
        available_at=available,
    )
    session.add(task)
    await session.flush()
    return task


# --------------------------------------------------------------------------- 引擎
class TaskEngine:
    def __init__(self) -> None:
        self._sems: dict[str, asyncio.Semaphore] = {}
        self._inflight: set[str] = set()
        self._dispatcher: asyncio.Task | None = None
        self._stopping = False
        self._wake = asyncio.Event()
        self.running = False

    # ---- 并发控制 ----
    def _sem(self, category: str) -> asyncio.Semaphore:
        limits = {
            "script": settings.concurrency_script,
            "storyboard": settings.concurrency_storyboard,
            "video": settings.concurrency_video,
            "audio": settings.concurrency_audio,
            "render": settings.concurrency_render,
            "review": settings.concurrency_review,
            "default": settings.concurrency_default,
        }
        category = category if category in limits else "default"
        if category not in self._sems:
            self._sems[category] = asyncio.Semaphore(max(1, limits[category]))
        return self._sems[category]

    # ---- 生命周期 ----
    async def start(self) -> None:
        self._stopping = False
        await self._recover()
        self._dispatcher = asyncio.create_task(self._dispatch_loop())
        self.running = True
        logger.info("任务引擎已启动")

    async def stop(self) -> None:
        self._stopping = True
        self.running = False
        self._wake.set()
        if self._dispatcher:
            self._dispatcher.cancel()
            try:
                await self._dispatcher
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        logger.info("任务引擎已停止")

    def kick(self) -> None:
        self._wake.set()

    async def _recover(self) -> None:
        async with session_scope() as s:
            await s.execute(
                update(AgentTask)
                .where(AgentTask.status == "RUNNING")
                .values(status="PENDING", started_at=None)
            )
        logger.info("已恢复中断任务")

    # ---- 调度循环 ----
    async def _dispatch_loop(self) -> None:
        while not self._stopping:
            try:
                picked = await self._pick_due()
                for task_id, category in picked:
                    self._inflight.add(task_id)
                    asyncio.create_task(self._run_with_sem(task_id, category))
                if not picked:
                    try:
                        await asyncio.wait_for(self._wake.wait(), timeout=2.0)
                    except asyncio.TimeoutError:
                        pass
                    self._wake.clear()
            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001
                logger.exception("调度循环异常：%s", exc)
                await asyncio.sleep(2)

    async def _pick_due(self) -> list[tuple[str, str]]:
        now = datetime.now(timezone.utc)
        async with session_scope() as s:
            rows = (await s.execute(
                select(AgentTask.id, AgentTask.category, AgentTask.available_at)
                .where(AgentTask.status == "PENDING")
                .order_by(AgentTask.priority.asc(), AgentTask.created_at.asc())
                .limit(50)
            )).all()
        picked: list[tuple[str, str]] = []
        for tid, category, available_at in rows:
            if tid in self._inflight:
                continue
            if available_at is not None:
                aware = available_at if available_at.tzinfo else available_at.replace(tzinfo=timezone.utc)
                if aware > now:
                    continue
            picked.append((tid, category or "default"))
            if len(picked) >= 10:
                break
        return picked

    async def _run_with_sem(self, task_id: str, category: str) -> None:
        try:
            async with self._sem(category):
                await self.run_task(task_id)
        finally:
            self._inflight.discard(task_id)

    # ---- 单任务执行 ----
    async def run_task(self, task_id: str) -> None:
        from app.agents.registry import get_handler

        async with session_scope() as s:
            # 条件领取，避免重复执行
            res = await s.execute(
                update(AgentTask).where(AgentTask.id == task_id, AgentTask.status == "PENDING")
                .values(status="RUNNING", attempt=AgentTask.attempt + 1,
                        started_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
            )
            if res.rowcount == 0:
                return
            task = await s.get(AgentTask, task_id)
            project = await s.get(Project, task.project_id)
            if project is None:
                task.status = "FAILED"
                task.error = "项目不存在"
                return
            if project.status == "PAUSED":
                task.status = "PENDING"
                task.attempt = max(0, task.attempt - 1)
                return
            if project.budget_total > 0 and project.budget_spent >= project.budget_total:
                project.status = "PAUSED"
                task.status = "PENDING"
                task.attempt = max(0, task.attempt - 1)
                await log_event(s, project.id, "cost", "预算已耗尽，项目自动暂停", level="error")
                return
            episode = await s.get(Episode, task.episode_id) if task.episode_id else None
            ctx = TaskContext(s, task, project, episode)

            handler: Handler | None = get_handler(task.task_type)
            if handler is None:
                ctx.log(f"未知任务类型：{task.task_type}")
                task.status = "FAILED"
                task.error = f"未知任务类型 {task.task_type}"
                ctx.logs and setattr(task, "logs", ctx.logs)
                return

            try:
                result = await handler(ctx)
                task.result = result or {}
                task.status = "COMPLETED"
                task.cost = round(ctx.cost_total, 4)
                task.finished_at = datetime.now(timezone.utc)
                task.logs = (task.logs or []) + ctx.logs
                for step in ctx.steps:
                    await enqueue(s, step)
                await log_event(s, project.id, task.task_type,
                                f"{task.agent_role or task.task_type} 完成", data={"task_id": task.id})
            except PermanentError as exc:
                task.status = "MANUAL_REVIEW"
                task.error = f"不可重试：{exc}"
                task.finished_at = datetime.now(timezone.utc)
                task.logs = (task.logs or []) + ctx.logs
                await log_event(s, project.id, task.task_type, f"任务需人工介入：{exc}", level="error")
            except Exception as exc:  # noqa: BLE001
                logger.exception("任务失败 %s", task.task_type)
                task.error = str(exc)[:2000]
                task.logs = (task.logs or []) + ctx.logs
                task.cost = round(ctx.cost_total, 4)
                if task.attempt >= task.max_attempts:
                    task.status = "FAILED"
                    task.finished_at = datetime.now(timezone.utc)
                    await log_event(s, project.id, task.task_type,
                                    f"任务失败（已重试 {task.attempt} 次）：{exc}", level="error")
                    if episode is not None and task.episode_id:
                        episode.status = "FAILED"
                else:
                    backoff = settings.retry_backoff_seconds * (2 ** (task.attempt - 1))
                    task.status = "PENDING"
                    task.available_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
                await log_event(s, project.id, task.task_type,
                                f"任务异常：{str(exc)[:160]}", level="warning")
        self.kick()


engine = TaskEngine()
