"""真实供应商连通性自检。

在火山方舟开通模型后跑一遍，确认四个通道都能真正产出，而不是只看界面的通道名。

用法（在 backend 目录下）：
    .venv/Scripts/python.exe ../scripts/check_providers.py                # LLM + 图像 + 音频
    .venv/Scripts/python.exe ../scripts/check_providers.py --with-video   # 额外跑视频（耗时几分钟，会产生费用）
    .venv/Scripts/python.exe ../scripts/check_providers.py --only image

注意：图像 / 音频 / 视频都会真实计费，视频最贵，默认跳过。
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.config import settings  # noqa: E402
from app.providers.registry import providers  # noqa: E402
from app.services.storage import url_to_path  # noqa: E402

OK, FAIL, SKIP = "[OK]", "[FAIL]", "[SKIP]"


def show_file(uri: str) -> str:
    path = url_to_path(uri)
    if path and path.exists():
        return f"{path.name}  {path.stat().st_size / 1024:.1f} KB"
    return f"!! 未落盘：{uri}"


async def check_llm() -> None:
    started = time.perf_counter()
    result = await providers.llm.complete_json(
        system="你是结构化输出助手，只输出 JSON。",
        user='请输出 JSON：{"ok": true, "msg": "连通性测试"}',
        mock_builder=lambda: {"ok": True, "msg": "mock"},
        max_tokens=200,
    )
    print(f"  {OK} {time.perf_counter() - started:.1f}s  provider={result.provider}  data={result.data}")
    print(f"     usage={result.raw.get('usage')}")


async def check_image() -> None:
    started = time.perf_counter()
    result = await providers.image.generate(
        prompt="东方玄幻少年修士立绘，青白长袍，3D 动画电影质感，干净背景",
        size="768x1024", out_name="CHECK_IMAGE",
    )
    print(f"  {OK} {time.perf_counter() - started:.1f}s  provider={result.provider}")
    print(f"     {show_file(result.uri)}")


async def check_audio() -> None:
    started = time.perf_counter()
    result = await providers.audio.synthesize(
        text="九霄逆命，正式开机。", voice_id="zh_narrator", emotion="narration",
        duration=3.0, out_name="CHECK_AUDIO",
    )
    print(f"  {OK} {time.perf_counter() - started:.1f}s  provider={result.provider}  时长={result.duration}s")
    print(f"     {show_file(result.uri)}")


async def check_video() -> None:
    started = time.perf_counter()
    result = await providers.video.generate(
        prompt="东方玄幻少年修士站在山巅，衣袂随风飘动，镜头缓慢推近",
        duration=5.0, aspect_ratio="9:16", out_name="CHECK_VIDEO",
    )
    print(f"  {OK} {time.perf_counter() - started:.1f}s  provider={result.provider}  时长={result.duration}s")
    print(f"     {show_file(result.uri)}")


CHECKS = {"llm": check_llm, "image": check_image, "audio": check_audio, "video": check_video}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=list(CHECKS), help="只测某一个通道")
    parser.add_argument("--with-video", action="store_true", help="包含视频（慢且计费较高）")
    args = parser.parse_args()

    names = [args.only] if args.only else ["llm", "image", "audio"] + (["video"] if args.with_video else [])
    print(f"LLM={settings.llm_provider}/{settings.llm_model}")
    print(f"IMAGE={settings.image_provider}/{settings.image_model}")
    print(f"VIDEO={settings.video_provider}/{settings.video_model}")
    print(f"AUDIO={settings.audio_provider}/{settings.audio_model}\n")

    failed = []
    for name in names:
        provider = getattr(providers, name)
        print(f"[{name}] {type(provider).__name__}")
        if "mock" in type(provider).__name__.lower() or provider.name.startswith("mock"):
            print(f"  {SKIP} 当前是 Mock 通道，不产生真实媒体；要测真实接口请把 .env 的 PROVIDER 改为 openai\n")
            continue
        try:
            await CHECKS[name]()
        except Exception as exc:  # noqa: BLE001
            failed.append(name)
            print(f"  {FAIL} {type(exc).__name__}: {str(exc)[:900]}")
        print()

    print("=" * 60)
    print("全部通过" if not failed else f"未通过：{', '.join(failed)}")


if __name__ == "__main__":
    # Windows 控制台默认 GBK，避免中文/符号输出直接 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    asyncio.run(main())
