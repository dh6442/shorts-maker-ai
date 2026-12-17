"""FastAPI entrypoint for SHORTS MAKER AI v0.4."""
from __future__ import annotations

import mimetypes
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import trends
from .config import APP_VERSION, settings
from .jobs import JobStore, public_job
from .languages import LANGUAGES, parse_duration
from .pipeline import run_pipeline
from .schemas import GenerateRequest, TrendRequest

store = JobStore(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    store.cleanup_stale()
    yield
    store.shutdown()


app = FastAPI(
    title="SHORTS MAKER AI API",
    version=APP_VERSION,
    lifespan=lifespan,
    description=(
        "고조회수 쇼츠 원인 분석 + 5개 언어(한국어·태국어·일본어·영어·스페인어) "
        "원클릭 쇼츠 제작 API. API 키는 이 서버에만 보관합니다."
    ),
)

origins = ["*"] if settings.allow_origins.strip() == "*" else [
    origin.strip() for origin in settings.allow_origins.split(",") if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.media_dir), check_dir=False), name="media")


def _base_url(request: Request) -> str:
    return (settings.public_base_url or str(request.base_url)).rstrip("/")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index() -> str:
    caps = settings.capabilities()
    rows = "".join(
        f"<li><b>{key}</b>: {'준비됨' if value else '미설정'}</li>"
        for key, value in {
            "YouTube Data API": caps["youtube"],
            "LLM (OpenAI/Gemini)": caps["llm"],
            "TTS (edge-tts)": caps["tts"],
            "ffmpeg 렌더링": caps["ffmpeg"],
            "Pexels B-roll 영상": caps["pexels"],
            "Pixabay B-roll 영상": caps["pixabay"],
            "키 없이 사진 B-roll (Openverse)": True,
        }.items()
    )
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SHORTS MAKER AI API v{APP_VERSION}</title>
<style>body{{font-family:system-ui,sans-serif;background:#0b1626;color:#eaf2fa;margin:0;padding:32px;line-height:1.6}}
code{{background:#152941;padding:2px 6px;border-radius:6px}}a{{color:#7fe3bf}}
.card{{max-width:680px;margin:auto;background:#101f33;border:1px solid #233b56;border-radius:16px;padding:24px}}</style></head>
<body><div class="card"><h1>SHORTS MAKER AI API <small>v{APP_VERSION}</small></h1>
<p>안드로이드 앱의 <b>서버 주소</b>에 이 주소를 입력하면 실제 트렌드 분석과 영상 제작이 켜집니다.</p>
<ul>{rows}</ul>
<p>문서: <a href="/docs">/docs</a> · 상태: <a href="/api/health">/api/health</a></p>
<p><code>POST /api/trends/analyze</code> · <code>POST /api/shorts/generate</code> · <code>GET /api/shorts/jobs/{{job_id}}</code></p>
<p><code>GET /api/media/download/{{path}}</code> — MP4·음성 내려받기(Content-Disposition: attachment)</p>
</div></body></html>"""


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "service": "shorts-maker-ai",
        "version": APP_VERSION,
        "capabilities": settings.capabilities(),
        "languages": list(LANGUAGES.keys()),
        "mode": "demo" if not settings.youtube_api_key else "live",
    }


@app.get("/api/languages")
async def languages() -> Dict[str, Any]:
    return {
        "languages": [
            {
                "code": code,
                "name_ko": meta["name_ko"],
                "name_local": meta["name_local"],
                "flag": meta["flag"],
                "voices": meta["voices"],
            }
            for code, meta in LANGUAGES.items()
        ]
    }


@app.post("/api/trends/analyze")
async def analyze(request: TrendRequest) -> Dict[str, Any]:
    analysis = await trends.analyze_trends(request.model_dump(), settings)
    return analysis


@app.post("/api/shorts/generate")
async def generate(
    payload: GenerateRequest,
    request: Request,
    sync: bool = Query(default=False, description="true면 작업이 끝날 때까지 기다려 결과를 바로 반환"),
) -> Dict[str, Any]:
    req = payload.model_dump()
    req["duration"] = parse_duration(req["duration"])
    job = store.create(req)
    if sync:
        await run_pipeline(store.get(job["job_id"]), store)
        finished = store.get(job["job_id"])
        return public_job(finished or job, _base_url(request))
    store.submit(job["job_id"])
    data = public_job(job, _base_url(request))
    data["status_url"] = f"{_base_url(request)}/api/shorts/jobs/{job['job_id']}"
    return data


@app.get("/api/shorts/jobs/{job_id}")
async def get_job(job_id: str, request: Request) -> Dict[str, Any]:
    job = store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다. 서버가 재시작되었을 수 있습니다.")
    return public_job(job, _base_url(request))


@app.get("/api/media/download/{file_path:path}")
async def download_media(file_path: str, inline: bool = Query(default=False)) -> FileResponse:
    """Serve a generated file as a real download (MP4 / MP3 / JPG).

    ``inline=true`` keeps the browser preview behaviour; the default sends
    ``Content-Disposition: attachment`` so a phone browser or Android
    DownloadManager saves the file instead of playing it.
    """
    root = settings.media_dir.resolve()
    target = (root / file_path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다.")
    media_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    filename = f"{target.stem}{target.suffix}"
    if target.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        filename = f"shorts-maker-{filename}"
    return FileResponse(
        target,
        media_type=media_type,
        filename=filename,
        content_disposition_type="inline" if inline else "attachment",
    )


@app.delete("/api/shorts/jobs/{job_id}")
async def delete_job(job_id: str) -> Dict[str, Any]:
    deleted = store.delete(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    return {"ok": True, "job_id": job_id}

