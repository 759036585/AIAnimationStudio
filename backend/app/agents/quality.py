"""质量审核 Agent：规则引擎 + 可选的视觉模型复核，产出可定位到镜头的返工任务。"""
from __future__ import annotations

from sqlalchemy import select

from app.agents.base import BaseAgent
from app.core.ids import short_id
from app.models import Character, Episode, QualityReport, RenderJob, Scene, Script, Shot
from app.prompts.skills import QUALITY
from app.services.task_engine import PermanentError, Step, TaskContext
from app.workflows.episode_workflow import maybe_start_render, update_progress


async def save_report(ctx: TaskContext, target_type: str, target_id: str, score: float,
                      status: str, issues: list[dict]) -> QualityReport:
    report = QualityReport(
        id=short_id("QA", 12), project_id=ctx.project_id,
        episode_id=ctx.task.episode_id or "",
        target_type=target_type, target_id=target_id,
        score=round(score, 1), status=status, issues=issues, reviewer="quality_agent",
    )
    ctx.session.add(report)
    return report


class QualityAgent(BaseAgent):
    role = "quality_agent"
    skill = QUALITY

    # ------------------------------------------------------------------ 剧本审核
    async def review_script(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        script = (await ctx.session.execute(
            select(Script).where(Script.episode_id == episode.id).order_by(Script.version.desc())
        )).scalars().first()
        if script is None:
            raise PermanentError("待审剧本不存在")

        issues: list[dict] = []
        scenes = script.scenes or []
        total = sum(float(s.get("duration", 0)) for s in scenes)
        target = episode.duration_target or 180
        chars = {c.id for c in (await ctx.session.execute(
            select(Character).where(Character.project_id == ctx.project_id))).scalars().all()}
        protagonist = next((c for c in (await ctx.session.execute(
            select(Character).where(Character.project_id == ctx.project_id,
                                    Character.role == "protagonist"))).scalars().all()), None)

        if not scenes:
            ctx.issue("", "script_empty", "critical", "剧本没有任何场景", "", "重新生成剧本")
        if total < target * 0.85:
            ctx.issue("", "duration_short", "major", f"剧本总时长 {total:.0f}s 明显短于目标 {target}s",
                      f"total={total}", "补充场景或延长冲突段")
        if total > target * 1.15:
            ctx.issue("", "duration_long", "major", f"剧本总时长 {total:.0f}s 超出目标 {target}s",
                      f"total={total}", "删减冗余对白")
        for sc in scenes:
            if not sc.get("dialogue"):
                ctx.issue("", "dialogue_missing", "minor", f"场景 {sc.get('scene_id')} 缺少对白", "", "补充对白")
            for cid in sc.get("characters", []):
                if cid and cid not in chars:
                    ctx.issue("", "character_unknown", "critical",
                              f"场景 {sc.get('scene_id')} 引用了不存在的角色 {cid}", cid, "修正角色引用")
        if protagonist and scenes and not any(protagonist.id in (s.get("characters") or []) for s in scenes):
            ctx.issue("", "protagonist_absent", "major", "本集主角未出场", protagonist.id, "让主角参与核心冲突")

        score = 100 - sum({"critical": 30, "major": 12, "minor": 3}.get(i["severity"], 3) for i in ctx.issues)
        status = "PASS" if not any(i["severity"] == "critical" for i in ctx.issues) and score >= 75 else "REWORK"
        report = await save_report(ctx, "script", script.id, score, status, ctx.issues)
        ctx.log(f"剧本审核：{status}（{score} 分，{len(ctx.issues)} 个问题）")

        if status == "PASS":
            script.status = "APPROVED"
            episode.status = "SCRIPT"
            ctx.next(Step("episode.storyboard", payload={"script_id": script.id},
                          episode_id=episode.id, agent_role="storyboard_agent", category="storyboard"))
        else:
            script.status = "REJECTED"
            if ctx.attempt < 2:
                ctx.next(Step("episode.script",
                              payload={"feedback": {"issues": ctx.issues, "attempt": ctx.attempt}},
                              episode_id=episode.id, agent_role="episode_writer_agent",
                              category="script", idem=f"rw{ctx.attempt}"))
            else:
                episode.status = "REWORK"
                ctx.log("剧本连续两轮未通过，转人工处理")
        return {"report_id": report.id, "status": status, "score": score, "issues": len(ctx.issues)}

    # ------------------------------------------------------------------ 分镜审核
    async def review_storyboard(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        shots = (await ctx.session.execute(
            select(Shot).where(Shot.episode_id == episode.id).order_by(Shot.index)
        )).scalars().all()
        if not shots:
            raise PermanentError("待审分镜不存在")

        chars = {c.id for c in (await ctx.session.execute(
            select(Character).where(Character.project_id == ctx.project_id))).scalars().all()}
        scenes = {s.id for s in (await ctx.session.execute(
            select(Scene).where(Scene.project_id == ctx.project_id))).scalars().all()}
        target = episode.duration_target or 180
        total = sum(s.duration for s in shots)

        if len(shots) < 8:
            ctx.issue("", "shot_count_low", "major", f"镜头数 {len(shots)} 过少，节奏单调", "", "拆分更多镜头")
        if abs(total - target) > target * 0.1:
            ctx.issue("", "duration_mismatch", "major", f"镜头总时长 {total:.1f}s 与目标 {target}s 偏差过大",
                      f"total={total}", "调整镜头时长分配")
        for s in shots:
            if s.scene_id and s.scene_id not in scenes:
                ctx.issue(s.id, "scene_unknown", "critical", f"引用了不存在的场景 {s.scene_id}", s.scene_id, "修正场景引用")
            for cid in s.character_ids or []:
                if cid not in chars:
                    ctx.issue(s.id, "character_unknown", "critical", f"引用了不存在的角色 {cid}", cid, "修正角色引用")
            if s.duration > 15:
                ctx.issue(s.id, "shot_too_long", "major", f"单镜头 {s.duration}s 过长，模型难以稳定",
                          "", "拆分为两个镜头")
            if s.duration < 1:
                ctx.issue(s.id, "shot_too_short", "minor", "单镜头时长过短", "", "合并或延长")
            if not s.visual_prompt:
                ctx.issue(s.id, "prompt_missing", "major", "缺少视觉提示词", "", "补充 visual_prompt")

        score = 100 - sum({"critical": 30, "major": 10, "minor": 3}.get(i["severity"], 3) for i in ctx.issues)
        status = "PASS" if not any(i["severity"] == "critical" for i in ctx.issues) and score >= 75 else "REWORK"
        report = await save_report(ctx, "storyboard", episode.id, score, status, ctx.issues)
        ctx.log(f"分镜审核：{status}（{score} 分，{len(shots)} 个镜头，总时长 {total:.1f}s）")

        if status == "PASS":
            episode.status = "PRODUCING"
            for s in shots:
                ctx.next(Step("shot.video", shot_id=s.id, episode_id=episode.id,
                              agent_role="video_agent", category="video"))
                ctx.next(Step("shot.audio", shot_id=s.id, episode_id=episode.id,
                              agent_role="audio_agent", category="audio"))
        else:
            if ctx.attempt < 2:
                ctx.next(Step("episode.storyboard", payload={"feedback": {"issues": ctx.issues}},
                              episode_id=episode.id, agent_role="storyboard_agent",
                              category="storyboard", idem=f"rw{ctx.attempt}"))
            else:
                episode.status = "REWORK"
        return {"report_id": report.id, "status": status, "score": score}

    # ------------------------------------------------------------------ 镜头审核
    async def review_shot(self, ctx: TaskContext) -> dict:
        shot = await ctx.session.get(Shot, ctx.task.shot_id)
        if shot is None:
            raise PermanentError("待审镜头不存在")

        if not shot.video_uri:
            ctx.issue(shot.id, "video_missing", "critical", "镜头没有生成视频", "", "重新生成")
        if not (1 <= shot.duration <= 15):
            ctx.issue(shot.id, "duration_invalid", "major", f"时长 {shot.duration}s 不合法", "", "调整时长")
        if not shot.visual_prompt:
            ctx.issue(shot.id, "prompt_missing", "minor", "缺少视觉提示词", "", "补充分镜描述")
        if not shot.reference_assets:
            ctx.issue(shot.id, "ref_missing", "major", "镜头未引用任何参考资产，人物一致性风险高",
                      "", "绑定角色/场景参考图")

        score = 100 - sum({"critical": 40, "major": 12, "minor": 3}.get(i["severity"], 3) for i in ctx.issues)
        status = "PASS" if score >= 75 and not any(i["severity"] == "critical" for i in ctx.issues) else "REWORK"
        shot.review = {"status": status, "score": round(score, 1), "issues": ctx.issues}
        await save_report(ctx, "shot", shot.id, score, status, ctx.issues)

        if status == "PASS":
            shot.status = "APPROVED"
            await update_progress(ctx, shot.episode_id)
            await maybe_start_render(ctx, shot.episode_id)
        elif shot.attempt >= 3:
            shot.status = "FAILED"
            episode = await ctx.session.get(Episode, shot.episode_id)
            if episode:
                episode.status = "REWORK"
            ctx.log(f"{shot.id} 连续 {shot.attempt} 次未通过，进入人工处理队列")
        else:
            shot.status = "REWORK"
            ctx.next(Step("shot.video", shot_id=shot.id, episode_id=shot.episode_id,
                          agent_role="video_agent", category="video", idem=f"rw{shot.attempt}",
                          payload={"feedback": ctx.issues}))
        ctx.log(f"镜头审核 {shot.id}：{status}（{score} 分）")
        return {"shot_id": shot.id, "status": status, "score": score}

    # ------------------------------------------------------------------ 整集审核
    async def review_episode(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        shots = (await ctx.session.execute(
            select(Shot).where(Shot.episode_id == episode.id).order_by(Shot.index)
        )).scalars().all()
        job = (await ctx.session.execute(
            select(RenderJob).where(RenderJob.episode_id == episode.id).order_by(RenderJob.created_at.desc())
        )).scalars().first()

        if job is None or not job.output_uri:
            ctx.issue("", "render_missing", "critical", "缺少成片输出", "", "重新渲染")
        if not episode.subtitle_uri:
            ctx.issue("", "subtitle_missing", "major", "缺少字幕文件", "", "重新生成字幕")
        bad = [s for s in shots if s.status != "APPROVED"]
        for s in bad:
            ctx.issue(s.id, "shot_not_approved", "critical", f"镜头状态为 {s.status}", "", "重新生成该镜头")

        pending_audio = [s for s in shots if s.dialogue and not s.audio_uri]
        for s in pending_audio[:10]:
            ctx.issue(s.id, "audio_missing", "major", "对白镜头缺少配音", "", "重新生成配音")

        total = sum(s.duration for s in shots)
        target = episode.duration_target or 180
        if shots and abs(total - target) > target * 0.15:
            ctx.issue("", "duration_mismatch", "major", f"成片时长 {total:.1f}s 与目标偏差过大", "", "调整剪辑")

        score = 100 - sum({"critical": 35, "major": 12, "minor": 3}.get(i["severity"], 3) for i in ctx.issues)
        status = "PASS" if score >= 75 and not any(i["severity"] == "critical" for i in ctx.issues) else "REWORK"
        report = await save_report(ctx, "episode", episode.id, score, status, ctx.issues)
        ctx.log(f"整集审核：{status}（{score} 分）")

        if status == "PASS":
            episode.status = "COMPLETED"
            episode.progress = 1.0
            ctx.next(Step("episode.publish", episode_id=episode.id,
                          agent_role="publishing_agent", category="default",
                          idem=f"p{report.id}"))
        else:
            episode.status = "REWORK"
            for s in bad[:20]:
                ctx.next(Step("shot.video", shot_id=s.id, episode_id=episode.id,
                              agent_role="video_agent", category="video",
                              idem=f"er{report.id}{s.index}"))
        return {"report_id": report.id, "status": status, "score": score, "issues": len(ctx.issues)}


agent = QualityAgent()
