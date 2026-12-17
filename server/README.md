# SHORTS MAKER AI · Backend (v0.3)

FastAPI service that powers the Android app: YouTube trend analysis, multilingual
script writing, TTS narration and 9:16 MP4 rendering. Every paid integration is
optional — without keys the API still answers with clearly labelled sample data.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Open <http://127.0.0.1:8000/api/health> or <http://127.0.0.1:8000/docs>.

Requirements: Python 3.10+, `ffmpeg`/`ffprobe` for MP4 rendering (Docker image
already includes them plus Korean/Thai/Japanese fonts).

## Endpoints

```
GET  /api/health
GET  /api/languages
POST /api/trends/analyze            {region_code, query, category, max_results, use_llm}
POST /api/shorts/generate           {topic, keyword, duration, languages, voice_tone, style}
                                    ?sync=true returns the finished job
GET  /api/shorts/jobs/{job_id}
DELETE /api/shorts/jobs/{job_id}
GET  /media/jobs/{job_id}/{file}
```

`languages` accepts `ko`, `th`, `ja`, `en`, `es` (any subset, max 5).

## Pipeline

1. `trends.analyze_trends` — mostPopular / search (YouTube Data API v3) → shorts
   only (≤90s) → view velocity, engagement, hook type, "why it worked" reasons.
   LLM sharpens the reasons when a key is set; otherwise heuristics + samples.
2. `scripts.generate_scripts` — one LLM prompt for all requested languages with
   the trend brief; falls back per language to hand-written templates.
3. `tts.build_narration` — edge-tts per sentence, padded and concatenated, with
   exact subtitle timings; silence fallback keeps the pipeline alive.
4. `render.render_video` — ffmpeg gradient background + ASS subtitles → H.264
   MP4 (1080×1920, yuv420p, faststart) plus a poster JPG.
5. `jobs` — in-memory store, `JOB_WORKERS` threads, media pruned by age.

## Tests

```bash
python -m pytest -q                 # fast, TTS/render disabled
python tests/manual_e2e.py ko,th    # real edge-tts + ffmpeg end-to-end
```

Media written by the manual test goes to `server/media-test/` (git-ignored).

## Deploy

- Render: `render.yaml` (Blueprint) or New Web Service → Docker → root `server`
- Fly.io: `fly.toml`
- Cloud Run: `gcloud run deploy --source .`

Free tiers sleep when idle and lose `/media` on restart; jobs are in memory.
Set `PUBLIC_BASE_URL` when a proxy rewrites the host used in download links.
