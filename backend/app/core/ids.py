"""统一 ID 生成规则：PROJECT_xxx / EP001 / CHAR_001 / SCENE_001 / EP001_SHOT_001。"""
from __future__ import annotations

import re
import uuid


def short_id(prefix: str, n: int = 8) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:n].upper()}"


def task_id() -> str:
    return short_id("TASK", 12)


def episode_id(index: int) -> str:
    return f"EP{index:03d}"


def episode_index(ep_id: str) -> int:
    m = re.search(r"(\d+)", ep_id)
    return int(m.group(1)) if m else 0


def shot_id(ep_id: str, index: int) -> str:
    return f"{ep_id}_SHOT_{index:03d}"


def char_id(index: int) -> str:
    return f"CHAR_{index:03d}"


def scene_id(index: int) -> str:
    return f"SCENE_{index:03d}"
