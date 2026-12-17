"""Runtime settings for the SHORTS MAKER AI backend.

Everything that costs money or needs an account (YouTube, OpenAI, Gemini) is
read from environment variables so the Android APK never carries a key.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is convenient locally but not required
    from dotenv import load_dotenv
except ModuleNotFoundError:  # pragma: no cover
    def load_dotenv(*_args, **_kwargs):  # type: ignore
        return False

SERVER_DIR = Path(__file__).resolve().parent.parent
load_dotenv(SERVER_DIR / ".env")

APP_VERSION = "0.4.0"


def _flag(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    # --- integrations (all optional) -------------------------------------
    youtube_api_key: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # --- stock B-roll (optional; keyless providers exist) ----------------
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    stock_providers: str = ""  # override order, e.g. "pexels,openverse"
    stock_video_enabled: bool = True
    stock_concurrency: int = 3
    stock_max_bytes: int = 45_000_000
    max_scene_seconds: float = 6.5

    # --- media / rendering ----------------------------------------------
    media_dir: Path = field(default_factory=lambda: SERVER_DIR / "media")
    public_base_url: str = ""  # e.g. https://my-api.onrender.com
    tts_enabled: bool = True
    render_enabled: bool = True
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    render_width: int = 1080
    render_height: int = 1920
    render_fps: int = 30
    render_preset: str = "veryfast"
    render_crf: int = 26
    render_max_seconds: int = 120

    # --- jobs ------------------------------------------------------------
    job_workers: int = 2
    max_jobs: int = 40
    keep_jobs_hours: int = 12
    http_timeout: float = 45.0

    allow_origins: str = "*"

    @classmethod
    def from_env(cls) -> "Settings":
        media = Path(os.getenv("MEDIA_DIR") or (SERVER_DIR / "media")).resolve()
        return cls(
            youtube_api_key=os.getenv("YOUTUBE_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip(),
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            stock_providers=os.getenv("STOCK_PROVIDERS", "").strip(),
            stock_video_enabled=_flag("STOCK_VIDEO_ENABLED", True),
            stock_concurrency=max(1, _int("STOCK_CONCURRENCY", 3)),
            stock_max_bytes=max(2_000_000, _int("STOCK_MAX_BYTES", 45_000_000)),
            max_scene_seconds=max(3.0, _float("MAX_SCENE_SECONDS", 6.5)),
            media_dir=media,
            public_base_url=os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/"),
            tts_enabled=_flag("TTS_ENABLED", True),
            render_enabled=_flag("RENDER_ENABLED", True),
            ffmpeg_bin=os.getenv("FFMPEG_BIN", "ffmpeg"),
            ffprobe_bin=os.getenv("FFPROBE_BIN", "ffprobe"),
            render_width=_int("RENDER_WIDTH", 1080),
            render_height=_int("RENDER_HEIGHT", 1920),
            render_fps=_int("RENDER_FPS", 30),
            render_preset=os.getenv("RENDER_PRESET", "veryfast"),
            render_crf=_int("RENDER_CRF", 26),
            render_max_seconds=_int("RENDER_MAX_SECONDS", 120),
            job_workers=max(1, _int("JOB_WORKERS", 2)),
            max_jobs=max(4, _int("MAX_JOBS", 40)),
            keep_jobs_hours=max(1, _int("KEEP_JOBS_HOURS", 12)),
            http_timeout=float(_int("HTTP_TIMEOUT", 45)),
            allow_origins=os.getenv("ALLOW_ORIGINS", "*").strip() or "*",
        )

    # ------------------------------------------------------------------
    def capabilities(self) -> dict:
        have_ffmpeg = bool(shutil.which(self.ffmpeg_bin))
        try:
            import edge_tts  # noqa: F401
            have_edge = True
        except ModuleNotFoundError:
            have_edge = False
        broll = (
            "pexels"
            if self.pexels_api_key
            else "pixabay"
            if self.pixabay_api_key
            else "openverse"
        )
        return {
            "youtube": bool(self.youtube_api_key),
            "llm": bool(self.openai_api_key or self.gemini_api_key),
            "llm_provider": (
                "openai" if self.openai_api_key else ("gemini" if self.gemini_api_key else None)
            ),
            "tts": bool(self.tts_enabled and have_edge),
            "ffmpeg": bool(self.render_enabled and have_ffmpeg),
            "pexels": bool(self.pexels_api_key),
            "pixabay": bool(self.pixabay_api_key),
            "broll": broll,
            "broll_video": bool((self.pexels_api_key or self.pixabay_api_key) and self.stock_video_enabled),
            "demo_trends": not bool(self.youtube_api_key),
        }


settings = Settings.from_env()
settings.media_dir.mkdir(parents=True, exist_ok=True)
