"""Manual end-to-end check with real TTS + ffmpeg (not run by pytest).

Usage: cd server && python tests/manual_e2e.py ko,th
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("TTS_ENABLED", "1")
os.environ.setdefault("RENDER_ENABLED", "1")
os.environ.setdefault("MEDIA_DIR", str(Path(__file__).resolve().parents[1] / "media-test"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def main() -> None:
    langs = (sys.argv[1] if len(sys.argv) > 1 else "ko").split(",")
    client = TestClient(app)
    started = time.time()
    response = client.post(
        "/api/shorts/generate",
        params={"sync": "true"},
        json={
            "topic": "science",
            "duration": 30,
            "languages": langs,
            "voice_tone": "soft_woman",
            "style": "informative",
            "include_trends": True,
            "render_video": True,
            "render_audio": True,
        },
    )
    print("http", response.status_code, "elapsed", round(time.time() - started, 1))
    data = response.json()
    print(json.dumps(
        {k: data.get(k) for k in ("status", "progress", "stage", "error", "warnings")},
        ensure_ascii=False,
        indent=1,
    ))
    for code, asset in (data.get("assets") or {}).items():
        print(code, asset.get("duration_sec"), "s", "audio:", asset.get("audio_url", "").split("/media/")[-1],
              "video:", asset.get("video_url", "").split("/media/")[-1])
        print("   b-roll:", asset.get("broll"))
        for scene in asset.get("scenes") or []:
            media = scene.get("broll") or {}
            print(
                "   scene", scene["index"], scene["role"], f"{scene['start']}-{scene['end']}s",
                scene["keywords"], "->", media.get("provider"), media.get("kind"), media.get("author"),
            )
    print("media dir:", os.environ["MEDIA_DIR"])


if __name__ == "__main__":
    main()
