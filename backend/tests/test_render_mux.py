"""剪辑混流的离线回归测试。

不调用任何外部 API：用 lavfi 生成画面、用 Mock TTS 生成真实 WAV，
验证「配音短则补静音 / 长则截断 / 无配音补静音轨 / 拼接后音画俱在」。
ffmpeg 不可用时自动跳过。
"""
from __future__ import annotations

import subprocess

import pytest

from app.agents.editor import mux_shot_command
from app.services.media_tools import ffmpeg_bin

FFMPEG = ffmpeg_bin()
pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg 不可用")


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")[-1500:]


def _info(path) -> str:
    result = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True)
    return result.stderr.decode("utf-8", "replace")


def _make_clip(path, seconds: int) -> None:
    _run([FFMPEG, "-y", "-f", "lavfi", "-i",
          f"testsrc=duration={seconds}:size=720x1280:rate=24", "-pix_fmt", "yuv420p", str(path)])


def _make_wav(path, seconds: float) -> None:
    # 440Hz 正弦波，等价于 Mock TTS 产出的合法 WAV
    _run([FFMPEG, "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
          "-ar", "22050", "-ac", "1", str(path)])


def _duration(info: str) -> float:
    for line in info.splitlines():
        if "Duration" in line:
            stamp = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = stamp.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise AssertionError(f"未找到 Duration：{info[:400]}")


def test_mux_pads_short_audio_and_trims_long_audio(tmp_path):
    # 配音比画面短 → 分段长度以画面为准，音轨补静音
    video, audio, seg = tmp_path / "v.mp4", tmp_path / "a.wav", tmp_path / "seg.mp4"
    _make_clip(video, 3)
    _make_wav(audio, 1.0)
    _run(mux_shot_command(FFMPEG, video, audio, seg))
    info = _info(seg)
    assert abs(_duration(info) - 3.0) < 0.2
    assert "Audio: aac" in info

    # 配音比画面长 → 截断到画面长度，不能拖长镜头
    seg2 = tmp_path / "seg2.mp4"
    _make_wav(audio, 8.0)
    _run(mux_shot_command(FFMPEG, video, audio, seg2))
    assert abs(_duration(_info(seg2)) - 3.0) < 0.2


def test_mux_without_audio_still_has_audio_track(tmp_path):
    video, seg = tmp_path / "v.mp4", tmp_path / "seg.mp4"
    _make_clip(video, 2)
    _run(mux_shot_command(FFMPEG, video, None, seg))
    info = _info(seg)
    assert "Audio: aac" in info, "无配音镜头也必须带静音轨，否则拼接后声道不一致"
    assert abs(_duration(info) - 2.0) < 0.2


def test_concat_segments_keeps_video_and_audio(tmp_path):
    segments = []
    for i, with_audio in enumerate([True, False], start=1):
        video, seg = tmp_path / f"v{i}.mp4", tmp_path / f"seg{i}.mp4"
        _make_clip(video, 2)
        audio = None
        if with_audio:
            audio = tmp_path / f"a{i}.wav"
            _make_wav(audio, 1.0)
        _run(mux_shot_command(FFMPEG, video, audio, seg))
        segments.append(seg)

    lst = tmp_path / "concat.txt"
    lst.write_text("\n".join(f"file '{s.as_posix()}'" for s in segments), encoding="utf-8")
    final = tmp_path / "final.mp4"
    _run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(final)])

    info = _info(final)
    assert "Video: h264" in info and "Audio: aac" in info
    assert abs(_duration(info) - 4.0) < 0.3
