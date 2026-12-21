"""核心逻辑单元测试（不依赖数据库与外部 API）。"""
from __future__ import annotations

from types import SimpleNamespace

from app.agents.editor import build_srt
from app.core.ids import episode_id, shot_id
from app.providers import mock_content as mock
from app.workflows.batch_workflow import next_batch, plan_batches


def _project():
    return SimpleNamespace(id="PROJECT_TEST01", name="测试", logline="", genre="东方玄幻",
                           visual_style="3D 动画", audience="18-35 岁", episode_duration=180)


def test_id_generation():
    assert episode_id(1) == "EP001"
    assert episode_id(50) == "EP050"
    assert shot_id("EP001", 3) == "EP001_SHOT_003"


def test_outline_has_required_fields():
    episodes = mock.build_outline(_project(), 5)
    assert len(episodes) == 5
    for ep in episodes:
        for field in ("episode_id", "episode_title", "core_conflict", "opening_hook",
                      "main_plot", "climax", "ending_hook", "foreshadowing", "continuity_constraints"):
            assert field in ep
        assert ep["main_plot"]


def test_storyboard_duration_and_bounds():
    project = _project()
    characters = [{"id": "CHAR_001", "name": "林越", "role": "protagonist"},
                  {"id": "CHAR_002", "name": "苏璃", "role": "female_lead"}]
    scenes = [{"id": "SCENE_001", "name": "主城长街", "lighting": "暖光"},
              {"id": "SCENE_002", "name": "主角居所", "lighting": "柔光"}]
    script = mock.build_script(project, {"episode_id": "EP001", "duration_target": 180},
                               characters, scenes, None)
    shots = mock.build_storyboard(project, {"episode_id": "EP001", "duration_target": 180},
                                  script, 24, characters, scenes)
    assert len(shots) == 24
    total = sum(s["duration"] for s in shots)
    assert abs(total - 180) < 3, total
    assert all(1 <= s["duration"] <= 12 for s in shots)


def test_srt_builder():
    shots = [
        SimpleNamespace(dialogue="第一句", duration=3.0),
        SimpleNamespace(dialogue="", duration=2.0),
        SimpleNamespace(dialogue="第三句", duration=2.5),
    ]
    srt = build_srt(shots)
    assert "第一句" in srt and "第三句" in srt
    assert "00:00:05,000" in srt


def test_batch_plan():
    batches = plan_batches(12)
    assert batches[0]["start"] == 1 and batches[0]["end"] == 5
    assert batches[-1]["start"] == 11
    assert next_batch(5, 12)["start"] == 6
    assert next_batch(12, 12) is None


def test_character_voice_and_prompt():
    chars = mock.build_characters(_project())
    assert len(chars) == 4
    assert all(c["prompt"] for c in chars)
    assert len({c["name"] for c in chars}) == 4
