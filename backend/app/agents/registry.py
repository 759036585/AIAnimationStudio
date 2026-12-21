"""任务类型 → Agent 处理器注册表（白名单，Agent 无法调用未登记能力）。"""
from __future__ import annotations

from app.agents import audio as audio_agent
from app.agents import character_design, editor, publishing, scene_design, storyboard, video, worldbuilding
from app.agents import cost_agent, producer, quality
from app.agents import writer
from app.services.task_engine import Handler, TaskContext

_REGISTRY: dict[str, tuple[str, object]] = {
    # 制片
    "project.bootstrap": ("producer_agent", producer.agent),
    "episode.run": ("producer_agent", producer.agent),
    "batch.run": ("producer_agent", producer.agent),
    "cost.report": ("cost_agent", producer.agent),
    # 内容
    "world.build": ("world_agent", worldbuilding.agent),
    "outline.generate": ("head_writer_agent", writer.head_writer),
    "episode.script": ("episode_writer_agent", writer.episode_writer),
    # 视觉资产
    "character.design": ("character_agent", character_design.agent),
    "scene.design": ("scene_agent", scene_design.agent),
    "episode.storyboard": ("storyboard_agent", storyboard.agent),
    # 生产
    "shot.video": ("video_agent", video.agent),
    "shot.audio": ("audio_agent", audio_agent.agent),
    # 审核
    "episode.review_script": ("quality_agent", quality.agent),
    "episode.review_storyboard": ("quality_agent", quality.agent),
    "shot.review": ("quality_agent", quality.agent),
    "episode.review": ("quality_agent", quality.agent),
    # 后期
    "episode.render": ("editor_agent", editor.agent),
    "episode.publish": ("publishing_agent", publishing.agent),
}

_METHODS = {
    "episode.review_script": "review_script",
    "episode.review_storyboard": "review_storyboard",
    "shot.review": "review_shot",
    "episode.review": "review_episode",
}


def get_handler(task_type: str) -> Handler | None:
    entry = _REGISTRY.get(task_type)
    if entry is None:
        return None
    _, agent_obj = entry
    method = _METHODS.get(task_type)
    if method:
        return getattr(agent_obj, method)
    return agent_obj.handle


def list_agents() -> list[dict]:
    return [
        {"task_type": k, "agent_role": v[0], "agent_class": type(v[1]).__name__}
        for k, v in _REGISTRY.items()
    ]
