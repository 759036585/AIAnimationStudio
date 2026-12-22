"""剪辑合成 Agent：排序镜头、合并音轨、生成字幕/封面/成片。

当前环境若无真实视频素材（Mock 模式），会输出「分镜预览包 + 字幕 + 清单」，
并在 render_report 中明确标注原因，绝不伪造 MP4。
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

from sqlalchemy import select

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.ids import short_id
from app.models import Episode, RenderJob, Shot
from app.providers.registry import providers
from app.prompts.skills import EDITOR
from app.services.media_tools import ffmpeg_bin
from app.services import storage
from app.services.task_engine import PermanentError, Step, TaskContext


def _ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(shots: list[Shot]) -> str:
    lines: list[str] = []
    cursor = 0.0
    idx = 0
    for shot in shots:
        if shot.dialogue.strip():
            idx += 1
            lines.append(str(idx))
            lines.append(f"{_ts(cursor)} --> {_ts(cursor + shot.duration)}")
            lines.append(shot.dialogue.strip())
            lines.append("")
        cursor += shot.duration
    return "\n".join(lines)


def mux_shot_command(ffmpeg_exe: str, video: Path, audio: Path | None, target: Path) -> list[str]:
    """单镜头合成命令：画面 + 配音 → 统一编码的分段 mp4。

    有配音时用 apad 把音轨补成无限长，配合 -shortest 以视频长度为准：
    配音短则自动补静音、长则截断，因此不必先探测两边时长。
    无配音时塞一条静音轨，保证每个分段都有音轨，否则 concat 后整片声道不一致。
    """
    cmd = [ffmpeg_exe, "-y", "-i", str(video)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-vf", "setsar=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
            "-c:a", "aac", "-ar", "44100", "-ac", "2"]
    if audio:
        cmd += ["-af", "apad"]
    return cmd + ["-shortest", str(target)]


def build_preview_html(episode: Episode, project_name: str, shots: list[Shot], ffmpeg_ok: bool) -> str:
    cards = []
    cursor = 0.0
    for s in shots:
        visual = (f'<img src="{s.video_uri}" alt="{s.id}" />' if s.video_uri.endswith(".svg")
                  else f'<video src="{s.video_uri}" controls></video>' if s.video_uri else '<div class="empty">无视频</div>')
        audio = f'<audio src="{s.audio_uri}" controls></audio>' if s.audio_uri else '<span class="muted">（无对白）</span>'
        cards.append(f"""
        <div class="shot">
          <div class="frame">{visual}</div>
          <div class="meta">
            <div class="row"><b>{s.id}</b><span class="tag">{s.status}</span></div>
            <div class="row small">#{s.index} · {s.duration:.1f}s · {s.shot_type} · {s.camera_movement}</div>
            <div class="row small">进场 {_ts(cursor)}</div>
            <div class="row action">{s.action}</div>
            <div class="row line">「{s.dialogue or '—'}」</div>
            <div class="row">{audio}</div>
          </div>
        </div>""")
        cursor += s.duration
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{episode.id} 分镜预览 · {project_name}</title>
<style>
body{{margin:0;background:#0b1020;color:#e5e7eb;font-family:"Microsoft YaHei",system-ui,sans-serif}}
header{{padding:20px 28px;border-bottom:1px solid #1f2937;display:flex;justify-content:space-between;align-items:center}}
h1{{font-size:18px;margin:0}} .muted{{color:#6b7280;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;padding:20px}}
.shot{{background:#111827;border:1px solid #1f2937;border-radius:12px;overflow:hidden}}
.frame img,.frame video{{width:100%;display:block;aspect-ratio:9/16;object-fit:cover;background:#000}}
.empty{{aspect-ratio:9/16;display:flex;align-items:center;justify-content:center;color:#4b5563}}
.meta{{padding:12px}} .row{{margin:4px 0;font-size:13px}} .small{{color:#9ca3af;font-size:12px}}
.action{{color:#d1d5db}} .line{{color:#fde68a}} .tag{{margin-left:8px;font-size:11px;background:#1d4ed8;padding:1px 6px;border-radius:4px}}
audio{{width:100%;height:32px;margin-top:6px}}
</style></head><body>
<header>
  <div><h1>{episode.id} · {episode.title}</h1><div class="muted">{project_name} · 共 {len(shots)} 个镜头 · 总时长 {sum(s.duration for s in shots):.1f}s</div></div>
  <div class="muted">渲染模式：{'ffmpeg 可用' if ffmpeg_ok else '预览包（当前素材为 Mock 分镜帧，未接入真实视频模型）'}</div>
</header>
<div class="grid">{''.join(cards)}</div>
</body></html>"""


class EditorAgent(BaseAgent):
    role = "editor_agent"
    skill = EDITOR

    async def handle(self, ctx: TaskContext) -> dict:
        episode = ctx.episode
        if episode is None:
            raise PermanentError("缺少 episode_id")
        shots = (await ctx.session.execute(
            select(Shot).where(Shot.episode_id == episode.id).order_by(Shot.index)
        )).scalars().all()
        if not shots:
            raise PermanentError("没有可剪辑的镜头")

        missing = [s.id for s in shots if not s.video_uri]
        if missing:
            raise PermanentError(f"{len(missing)} 个镜头缺少视频，无法剪辑：{missing[:5]}")

        ctx.log(f"开始合成 {episode.id}，共 {len(shots)} 个镜头")
        srt = build_srt(shots)
        srt_uri = await storage.write_text(f"episodes/{episode.id}/{episode.id}.srt", srt)

        ffmpeg_exe = ffmpeg_bin()
        ffmpeg_ok = bool(ffmpeg_exe)
        real_clips = all(not s.video_uri.endswith(".svg") for s in shots) and all(
            (storage.url_to_path(s.video_uri) or Path()).exists() for s in shots)
        mode = "ffmpeg" if (ffmpeg_ok and real_clips) else "preview"
        out_uri = ""
        report: dict = {"mode": mode, "ffmpeg": ffmpeg_ok, "real_clips": real_clips,
                        "shots": len(shots), "duration": round(sum(s.duration for s in shots), 2)}

        if mode == "ffmpeg":
            out_path = settings.media_path / "episodes" / episode.id
            seg_dir = out_path / "segments"
            seg_dir.mkdir(parents=True, exist_ok=True)
            target = out_path / f"{episode.id}.mp4"
            try:
                # 逐镜头先把配音混进画面并统一编码，再 concat -c copy 无损拼接。
                # 直接拼接原始素材会丢掉整条音轨，成片是哑的。
                lines = []
                for s in shots:
                    video = storage.url_to_path(s.video_uri)
                    audio = storage.url_to_path(s.audio_uri) if s.audio_uri else None
                    if audio is not None and not audio.exists():
                        audio = None
                    seg = seg_dir / f"{s.id}.mp4"
                    cmd = mux_shot_command(ffmpeg_exe, video, audio, seg)
                    # ffmpeg 可能跑很久：先提交事务释放 SQLite 写锁，再丢线程池，
                    # 避免同步 subprocess 阻塞事件循环。
                    await ctx.checkpoint()
                    await asyncio.to_thread(subprocess.run, cmd, check=True,
                                            capture_output=True, timeout=1800)
                    lines.append(f"file '{seg.as_posix()}'")
                    report["muxed_audio"] = report.get("muxed_audio", 0) + (1 if audio else 0)
                list_file = out_path / "concat.txt"
                list_file.write_text("\n".join(lines), encoding="utf-8")
                cmd = [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                       "-c", "copy", str(target)]
                await ctx.checkpoint()
                await asyncio.to_thread(subprocess.run, cmd, check=True,
                                        capture_output=True, timeout=1800)
                out_uri = f"/media/episodes/{episode.id}/{target.name}"
                report["command"] = " ".join(cmd)
            except subprocess.CalledProcessError as exc:
                # 只有返回码没法排查，把 ffmpeg 的 stderr 留下来
                report["ffmpeg_error"] = (exc.stderr or b"").decode("utf-8", "replace")[-1500:]
                mode = "preview"
            except Exception as exc:  # noqa: BLE001
                report["ffmpeg_error"] = str(exc)[:500]
                mode = "preview"
        if not out_uri:
            html = build_preview_html(episode, ctx.project.name, shots, ffmpeg_ok)
            out_uri = await storage.write_text(f"episodes/{episode.id}/{episode.id}_preview.html", html)
            report["note"] = "当前无可拼接的真实视频素材，已输出分镜预览包"

        manifest = {
            "episode_id": episode.id, "project_id": ctx.project_id,
            "shots": [{"shot_id": s.id, "index": s.index, "duration": s.duration,
                       "video": s.video_uri, "audio": s.audio_uri,
                       "dialogue": s.dialogue, "speaker": s.speaker} for s in shots],
            "subtitle": srt_uri, "output": out_uri,
        }
        manifest_uri = await storage.write_text(
            f"episodes/{episode.id}/manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

        await ctx.checkpoint()  # 封面生成 IO 前释放写锁
        cover = await providers.image.generate(
            prompt=f"{ctx.project.name} 第{episode.index}集 封面 · {episode.title}",
            negative_prompt="", size="1080x1920", out_name=f"{episode.id}_cover",
        )
        await ctx.spend("image", cover.cost, "封面图")
        await ctx.spend("render", settings.cost_render_per_episode, "剪辑渲染")

        job = RenderJob(
            id=short_id("RENDER", 12), project_id=ctx.project_id, episode_id=episode.id,
            status="COMPLETED" if out_uri else "FAILED", output_uri=out_uri,
            subtitle_uri=srt_uri, cover_uri=cover.uri, report={**report, "manifest": manifest_uri},
        )
        ctx.session.add(job)

        episode.final_video_uri = out_uri
        episode.subtitle_uri = srt_uri
        episode.cover_uri = cover.uri
        episode.status = "REVIEWING"
        episode.progress = 0.95

        for s in shots:
            await storage.register_asset(
                ctx.session, ctx.project_id, "episode", episode.id, "video", out_uri,
                self.role, ctx.task.id, approval_status="PENDING", meta={"render_job": job.id},
            )
            break

        ctx.log(f"合成完成（{mode}）：{out_uri}")
        ctx.next(Step("episode.review", episode_id=episode.id,
                      agent_role="quality_agent", category="review", payload={"render_job": job.id},
                      idem=f"r{job.id}"))
        return {"render_job": job.id, "output": out_uri, "subtitle": srt_uri, "mode": mode}


agent = EditorAgent()
