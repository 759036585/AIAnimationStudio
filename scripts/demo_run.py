"""命令行演示：创建项目 → 启动前期策划 → 生产前 N 集 → 打印进度。

用法：
    python scripts/demo_run.py                 # 默认 5 集大纲，生产第 1 集
    python scripts/demo_run.py --episodes 1 --shots 24
"""
from __future__ import annotations

import argparse
import sys
import time

import httpx

# Windows 控制台默认 GBK，统一输出编码避免中文/符号报错
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

BASE = "http://127.0.0.1:8000/api"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="灵枢纪元")
    ap.add_argument("--episodes", type=int, default=5, help="生成大纲的集数")
    ap.add_argument("--shots", type=int, default=24, help="单集镜头数")
    ap.add_argument("--produce", type=int, default=1, help="立即生产的集数")
    ap.add_argument("--budget", type=float, default=800.0)
    args = ap.parse_args()

    with httpx.Client(timeout=60) as c:
        try:
            c.get(f"{BASE}/system/health").raise_for_status()
        except Exception:
            print("后端未启动：请先运行 scripts/start_backend.ps1 或 uvicorn app.main:app")
            return 1

        project = c.post(f"{BASE}/projects", json={
            "name": args.name, "logline": "少年为追寻父亲之死真相，踏入灵枢争夺的漩涡。",
            "genre": "东方玄幻", "episode_count": args.episodes, "episode_duration": 180,
            "shots_per_episode": args.shots, "budget_total": args.budget,
            "auto_start": True, "initial_episodes": args.produce,
        }).json()
        pid = project["id"]
        print(f"已创建项目 {pid}，开始自动生产…\n")

        for i in range(240):
            ov = c.get(f"{BASE}/projects/{pid}/overview").json()
            eps = ov.get("episodes_by_status", {})
            print(f"[{i*5:>4}s] 阶段={ov['current_stage']:<14} 剧集={eps} "
                  f"镜头={ov['shots_approved']}/{ov['shots_total']} "
                  f"花费={ov['budget']['spent']:.2f} 元 任务={ov['tasks_by_status']}")
            if eps.get("COMPLETED", 0) >= args.produce and args.produce > 0:
                print("\n生产完成 ✅")
                for e in c.get(f"{BASE}/projects/{pid}/episodes").json():
                    if e["status"] == "COMPLETED":
                        print(f"  {e['id']} {e['title']} → {e['final_video_uri']}")
                return 0
            if ov["status"] == "PAUSED":
                print("\n项目已暂停（预算耗尽或人工暂停）")
                return 2
            time.sleep(5)
        print("\n超时，请到 Web 后台查看任务详情")
        return 3


if __name__ == "__main__":
    sys.exit(main())
