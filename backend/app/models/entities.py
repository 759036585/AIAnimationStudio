"""全部核心数据表。

约定：所有资产/任务都归属 project_id；镜头、剧本归属 episode_id；
JSON 字段统一使用 SQLAlchemy 的 JSON 类型（SQLite/PostgreSQL 均可）。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# --------------------------------------------------------------------------- 项目
class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    logline: Mapped[str] = mapped_column(Text, default="")
    genre: Mapped[str] = mapped_column(String(80), default="东方玄幻")
    audience: Mapped[str] = mapped_column(String(80), default="18-35 岁")
    visual_style: Mapped[str] = mapped_column(String(200), default="3D 动画，电影级光影")
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16")
    episode_count: Mapped[int] = mapped_column(Integer, default=50)
    episode_duration: Mapped[int] = mapped_column(Integer, default=180)

    status: Mapped[str] = mapped_column(String(32), default="DRAFT")  # DRAFT/RUNNING/PAUSED/COMPLETED
    current_stage: Mapped[str] = mapped_column(String(64), default="init")

    budget_total: Mapped[float] = mapped_column(Float, default=5000.0)
    budget_spent: Mapped[float] = mapped_column(Float, default=0.0)
    budget_warn_ratio: Mapped[float] = mapped_column(Float, default=0.8)

    config: Mapped[dict] = mapped_column(JSON, default=dict)
    risk_report: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 剧集
class Episode(Base, TimestampMixin):
    __tablename__ = "episodes"
    __table_args__ = (UniqueConstraint("project_id", "index", name="uq_episode_index"),)

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # EP001
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200), default="")
    logline: Mapped[str] = mapped_column(Text, default="")

    # 总编剧产出
    outline: Mapped[dict] = mapped_column(JSON, default=dict)
    # 单集剧情状态记忆
    story_state: Mapped[dict] = mapped_column(JSON, default=dict)

    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    # PENDING/SCRIPT/STORYBOARD/PRODUCING/RENDERING/REVIEWING/COMPLETED/REWORK/FAILED
    duration_target: Mapped[int] = mapped_column(Integer, default=180)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    final_video_uri: Mapped[str] = mapped_column(String(500), default="")
    subtitle_uri: Mapped[str] = mapped_column(String(500), default="")
    cover_uri: Mapped[str] = mapped_column(String(500), default="")


# --------------------------------------------------------------------------- 世界观
class StoryBible(Base, TimestampMixin):
    __tablename__ = "story_bible"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")  # DRAFT/APPROVED/LOCKED
    world_bible: Mapped[dict] = mapped_column(JSON, default=dict)
    factions: Mapped[dict] = mapped_column(JSON, default=dict)
    timeline: Mapped[dict] = mapped_column(JSON, default=dict)
    relationships: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 剧本
class Script(Base, TimestampMixin):
    __tablename__ = "scripts"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), ForeignKey("episodes.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")  # DRAFT/APPROVED/REJECTED
    scenes: Mapped[list] = mapped_column(JSON, default=list)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(String(64), default="writer_agent")
    review: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 角色
class Character(Base, TimestampMixin):
    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # CHAR_001
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(40), default="supporting")  # protagonist/antagonist/supporting
    profile: Mapped[dict] = mapped_column(JSON, default=dict)
    prompt: Mapped[str] = mapped_column(Text, default="")
    negative_prompt: Mapped[str] = mapped_column(Text, default="")
    voice_id: Mapped[str] = mapped_column(String(64), default="")
    ref_image_uri: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")
    version: Mapped[int] = mapped_column(Integer, default=1)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------- 场景
class Scene(Base, TimestampMixin):
    __tablename__ = "scenes"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # SCENE_001
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    prompt: Mapped[str] = mapped_column(Text, default="")
    lighting: Mapped[str] = mapped_column(String(120), default="")
    props: Mapped[list] = mapped_column(JSON, default=list)
    ref_image_uri: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")
    version: Mapped[int] = mapped_column(Integer, default=1)


# --------------------------------------------------------------------------- 镜头
class Shot(Base, TimestampMixin):
    __tablename__ = "shots"
    __table_args__ = (UniqueConstraint("episode_id", "index", name="uq_shot_index"),)

    id: Mapped[str] = mapped_column(String(24), primary_key=True)  # EP001_SHOT_001
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), ForeignKey("episodes.id"), index=True)
    index: Mapped[int] = mapped_column(Integer)

    scene_id: Mapped[str] = mapped_column(String(20), default="")
    character_ids: Mapped[list] = mapped_column(JSON, default=list)
    duration: Mapped[float] = mapped_column(Float, default=7.5)
    shot_type: Mapped[str] = mapped_column(String(40), default="medium")
    camera_movement: Mapped[str] = mapped_column(String(60), default="static")
    action: Mapped[str] = mapped_column(Text, default="")
    dialogue: Mapped[str] = mapped_column(Text, default="")
    speaker: Mapped[str] = mapped_column(String(20), default="")
    emotion: Mapped[str] = mapped_column(String(40), default="")
    visual_prompt: Mapped[str] = mapped_column(Text, default="")
    audio_cue: Mapped[str] = mapped_column(String(200), default="")
    transition: Mapped[str] = mapped_column(String(40), default="cut")
    reference_assets: Mapped[list] = mapped_column(JSON, default=list)

    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    # PENDING/GENERATING/GENERATED/REVIEWING/APPROVED/REWORK/FAILED
    video_uri: Mapped[str] = mapped_column(String(500), default="")
    audio_uri: Mapped[str] = mapped_column(String(500), default="")
    provider: Mapped[str] = mapped_column(String(40), default="")
    model: Mapped[str] = mapped_column(String(80), default="")
    generation_id: Mapped[str] = mapped_column(String(120), default="")
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    review: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 媒体资产
class MediaAsset(Base, TimestampMixin):
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(32), default="")  # shot/character/scene/episode
    entity_id: Mapped[str] = mapped_column(String(40), index=True, default="")
    asset_type: Mapped[str] = mapped_column(String(24), default="")  # video/audio/image/subtitle
    storage_uri: Mapped[str] = mapped_column(String(500), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by_agent: Mapped[str] = mapped_column(String(64), default="")
    source_task_id: Mapped[str] = mapped_column(String(40), default="")
    approval_status: Mapped[str] = mapped_column(String(24), default="PENDING")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- Agent 任务
class AgentTask(Base, TimestampMixin):
    __tablename__ = "agent_tasks"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_task_idem"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), ForeignKey("projects.id"), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), default="", index=True)
    shot_id: Mapped[str] = mapped_column(String(24), default="", index=True)

    agent_role: Mapped[str] = mapped_column(String(64), default="")
    task_type: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(24), default="default")  # script/storyboard/video/audio/render/review
    payload: Mapped[dict] = mapped_column(JSON, default=dict)

    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)
    # PENDING/RUNNING/RETRY_WAIT/REVIEWING/APPROVED/COMPLETED/FAILED/MANUAL_REVIEW/CANCELLED
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    priority: Mapped[int] = mapped_column(Integer, default=5)
    idempotency_key: Mapped[str] = mapped_column(String(200), default="")

    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    logs: Mapped[list] = mapped_column(JSON, default=list)
    cost: Mapped[float] = mapped_column(Float, default=0.0)

    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --------------------------------------------------------------------------- 模型调用
class ModelCall(Base, TimestampMixin):
    __tablename__ = "model_calls"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True, default="")
    task_id: Mapped[str] = mapped_column(String(40), index=True, default="")
    kind: Mapped[str] = mapped_column(String(24), default="llm")  # llm/image/video/audio
    provider: Mapped[str] = mapped_column(String(40), default="")
    model: Mapped[str] = mapped_column(String(80), default="")
    request: Mapped[dict] = mapped_column(JSON, default=dict)
    response: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="SUCCESS")
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)


# --------------------------------------------------------------------------- 质检
class QualityReport(Base, TimestampMixin):
    __tablename__ = "quality_reports"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), index=True, default="")
    target_type: Mapped[str] = mapped_column(String(24), default="episode")  # script/storyboard/shot/episode
    target_id: Mapped[str] = mapped_column(String(40), default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(24), default="PASS")  # PASS/REWORK/FAIL
    issues: Mapped[list] = mapped_column(JSON, default=list)
    reviewer: Mapped[str] = mapped_column(String(64), default="quality_agent")


# --------------------------------------------------------------------------- 成本
class ProductionCost(Base, TimestampMixin):
    __tablename__ = "production_costs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), index=True, default="")
    task_id: Mapped[str] = mapped_column(String(40), default="")
    category: Mapped[str] = mapped_column(String(24), default="video")
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[str] = mapped_column(String(300), default="")


# --------------------------------------------------------------------------- 渲染任务
class RenderJob(Base, TimestampMixin):
    __tablename__ = "render_jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    output_uri: Mapped[str] = mapped_column(String(500), default="")
    subtitle_uri: Mapped[str] = mapped_column(String(500), default="")
    cover_uri: Mapped[str] = mapped_column(String(500), default="")
    report: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 发布素材
class PublishPackage(Base, TimestampMixin):
    __tablename__ = "publish_packages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True)
    episode_id: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    hashtags: Mapped[list] = mapped_column(JSON, default=list)
    cover_text: Mapped[str] = mapped_column(String(200), default="")
    schedule: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- 事件日志
class EventLog(Base, TimestampMixin):
    __tablename__ = "event_logs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(32), index=True, default="")
    level: Mapped[str] = mapped_column(String(16), default="info")
    scope: Mapped[str] = mapped_column(String(64), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
