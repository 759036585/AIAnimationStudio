"""全局配置：所有外部服务通过环境变量注入，缺省时自动降级为 Mock Provider。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]  # f:/AIAnimationStudio


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(ROOT_DIR / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- 基础 ----------
    app_name: str = "AI 漫剧生产系统"
    debug: bool = True
    api_prefix: str = "/api"
    cors_origins: str = "*"

    # ---------- 数据库 ----------
    # 默认 SQLite，生产环境改为 postgresql+asyncpg://user:pwd@host:5432/studio
    database_url: str = f"sqlite+aiosqlite:///{(ROOT_DIR / 'data' / 'studio.db').as_posix()}"

    # ---------- 存储 ----------
    media_dir: str = str(ROOT_DIR / "media")

    # ---------- LLM ----------
    # 留空则使用内置 Mock LLM（结构完整、可离线演示全链路）
    llm_provider: str = "mock"  # mock | openai
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout: int = 300  # 推理模型思维链耗时较长，60s 容易中途超时
    llm_mock_fallback: bool = True  # 真实 LLM 失败时降级到 Mock，保证流水线不断
    # 推理模型（DeepSeek-R1 / V4-Pro、o1 等）的 max_tokens 是「思维链 + 正文」共享预算，
    # 思维链常烧掉 4000+ token。业务层传的 max_tokens 只表达正文需求，这里为思维链
    # 统一预留余量，否则正文被截断成非法 JSON（Unterminated string / Expecting ','）。
    # 对非推理模型无副作用：max_tokens 只是上限，不会真的产生这些 token。
    llm_reasoning_reserve: int = 8000

    # ---------- 图像 ----------
    image_provider: str = "mock"  # mock | openai | custom
    image_base_url: str = ""
    image_api_key: str = ""
    image_model: str = "gpt-image-1"

    # ---------- 视频 ----------
    video_provider: str = "mock"  # mock | openai（火山方舟 Seedance）
    video_base_url: str = ""
    video_api_key: str = ""
    video_model: str = ""
    video_resolution: str = "720p"  # Seedance 2.0-fast 仅支持 480p / 720p，非 fast 才有 1080p/4k
    video_generate_audio: bool = False  # 视频自带音轨；项目另有独立 TTS 配音，默认关避免双音轨
    video_poll_interval: int = 5
    video_poll_timeout: int = 900

    # ---------- 音频 ----------
    audio_provider: str = "mock"  # mock | openai（火山方舟 Seed-Audio）
    audio_base_url: str = ""
    audio_api_key: str = ""
    audio_model: str = "tts-1"
    audio_output_format: str = "mp3"  # wav | mp3 | pcm | ogg_opus
    audio_sample_rate: int = 44100

    # ---------- 渲染 ----------
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"

    # ---------- 生产参数 ----------
    episode_target_duration: int = 180
    episode_shot_count: int = 24
    max_task_attempts: int = 3
    retry_backoff_seconds: int = 10
    concurrency_script: int = 3
    concurrency_storyboard: int = 5
    concurrency_video: int = 2
    concurrency_audio: int = 5
    concurrency_render: int = 2
    concurrency_review: int = 3
    concurrency_default: int = 4

    # ---------- 成本（Mock 单价，真实单价请按供应商账单配置） ----------
    cost_llm_per_call: float = 0.02
    cost_image_per_image: float = 0.04
    cost_video_per_second: float = 0.30
    cost_audio_per_second: float = 0.01
    cost_render_per_episode: float = 0.0

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def media_path(self) -> Path:
        p = Path(self.media_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
