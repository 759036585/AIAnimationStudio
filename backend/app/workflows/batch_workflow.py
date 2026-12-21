"""50 集分批调度策略。

批次目标（对应方案 4.3）：
01-05 验证人物/画风/流程 → 06-10 验证流水线稳定性 → 11-20 正式批量
→ 21-30 / 31-40 批量 → 41-50 结局与全剧验收
"""
from __future__ import annotations

BATCHES = [
    {"name": "第一批：验证", "start": 1, "end": 5, "goal": "验证人物、画风与制作流程"},
    {"name": "第二批：稳定性", "start": 6, "end": 10, "goal": "验证流水线稳定性"},
    {"name": "第三批：批量生产", "start": 11, "end": 20, "goal": "正式批量生产"},
    {"name": "第四批：批量生产", "start": 21, "end": 30, "goal": "批量生产"},
    {"name": "第五批：批量生产", "start": 31, "end": 40, "goal": "批量生产"},
    {"name": "第六批：结局验收", "start": 41, "end": 50, "goal": "结局制作与全剧验收"},
]


def plan_batches(total_episodes: int) -> list[dict]:
    """按项目实际集数裁剪批次区间。"""
    out = []
    for b in BATCHES:
        if b["start"] > total_episodes:
            continue
        out.append({**b, "end": min(b["end"], total_episodes)})
    return out


def next_batch(current_end: int, total_episodes: int) -> dict | None:
    for b in plan_batches(total_episodes):
        if b["start"] > current_end:
            return b
    return None
