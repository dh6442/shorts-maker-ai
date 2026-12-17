# SHORTS MAKER AI · Backend (v0.4)

FastAPI service that powers the Android app: YouTube trend analysis, multilingual
script writing, TTS narration, **scene-by-scene stock B-roll matching** and
**multi-scene 9:16 MP4 rendering**. Every paid integration is optional — without
keys the API still answers with clearly labelled sample data and still renders a
real multi-scene video from free photo sources.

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
GET  /media/jobs/{job_id}/{file}            inline preview (Range supported)
GET  /api/media/download/jobs/{job_id}/{file}   attachment download (MP4/MP3/JPG)
GET  /api/media/download/...?inline=true        inline (same as /media/...)
```

`languages` accepts `ko`, `th`, `ja`, `en`, `es` (any subset, max 5).

Every finished asset carries both links:

| field | use |
| --- | --- |
| `video_url` / `poster_url` / `audio_url` | inline `<video>` / `<audio>` preview |
| `video_download_url` / `audio_download_url` | `Content-Disposition: attachment` download |
| `video_filename` / `audio_filename` | suggested file name (`shorts-maker-{job}-ko.mp4`) |

## B-roll providers (v0.4)

| provider | key | media | notes |
| --- | --- | --- | --- |
| Pexels | `PEXELS_API_KEY` | portrait HD **video**, then photo | free tier, best quality |
| Pixabay | `PIXABAY_API_KEY` | vertical **video**, then photo | free tier |
| Openverse | none | CC **photos** | keyless fallback, multilingual search |
| Wikimedia Commons | none | CC **photos** | keyless fallback, high resolution |
| Scene card | none | ffmpeg-generated animation | offline last resort |

Order is `pexels → pixabay → openverse → wikimedia → card`; override with
`STOCK_PROVIDERS`. Search results and downloaded clips are cached in
`MEDIA_DIR/stock-cache/`, so five languages of the same script download each
clip once. Attribution (provider, author, page, licence) is stored per scene
and returned in `assets[lang].scenes[].broll` and `assets[lang].credits`.

## Pipeline

1. `trends.analyze_trends` — mostPopular / search (YouTube Data API v3) → shorts
   only (≤90s) → view velocity, engagement, hook type, "why it worked" reasons.
2. `scripts.generate_scripts` — one LLM prompt for all requested languages with
   the trend brief; falls back per language to hand-written templates.
3. `tts.build_narration` — edge-tts per sentence, padded and concatenated, with
   exact subtitle timings; silence fallback keeps the pipeline alive.
4. `scenes.plan_scenes` — one timed shot per narration line (long lines are cut
   again), with English stock keywords, a local-language query and a Ken Burns
   motion per shot. Keywords come from a 45-concept, 5-language lexicon plus a
   topic theme; an LLM (when configured) adds extra tags. The same list is
   returned to the app as `scripts[lang].visuals`.
5. `stock.StockLibrary` — fetches one clip/photo per scene through the provider
   chain, de-duplicating shots inside a job and caching on disk.
6. `render.render_video` — normalises every shot to 1080×1920/30fps (photo shots
   get `zoompan` Ken Burns, video shots are trimmed and looped), `concat`s them
   with clean cuts, grades, vignettes, draws a progress bar and burns the ASS
   subtitles. Falls back to the v0.3 gradient renderer if the graph fails.
7. `jobs` — in-memory store, `JOB_WORKERS` threads, media pruned by age.

## Tests

```bash
python -m pytest -q                 # 34 tests, no network, TTS/render disabled
python tests/manual_e2e.py ko,th    # real edge-tts + stock fetch + ffmpeg end-to-end
```

Media written by the manual test goes to `server/media-test/` (git-ignored).

## Deploy

- Render: `render.yaml` (Blueprint) or New Web Service → Docker → root `server`
- Fly.io: `fly.toml`
- Cloud Run: `gcloud run deploy --source .`

Free tiers sleep when idle and lose `/media` on restart; jobs are in memory.
Set `PUBLIC_BASE_URL` when a proxy rewrites the host used in download links.
B-roll adds outbound traffic: roughly 8 clips per video, cached afterwards.
