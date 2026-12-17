import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Fast, deterministic tests: no network TTS, no ffmpeg rendering.
os.environ.setdefault("TTS_ENABLED", "0")
os.environ.setdefault("RENDER_ENABLED", "0")
os.environ.setdefault("YOUTUBE_API_KEY", "")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("MEDIA_DIR", tempfile.mkdtemp(prefix="shorts-test-"))
