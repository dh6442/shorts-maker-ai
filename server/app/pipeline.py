"""One-click generation pipeline: trend -> scripts -> TTS -> B-roll -> 9:16 MP4."""
from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from . import render, scenes as scene_planner, stock, tts, trends
from .config import Settings
from .languages import language_label, voice_for
from .scripts import generate_scripts


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _credits(scenes: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    seen: Dict[str, Dict[str, str]] = {}
    for scene in scenes:
        media = scene.get("media") or {}
        provider = media.get("provider")
        if not provider or provider == "card":
            continue
        key = f"{provider}|{media.get('author')}|{media.get('page_url')}"
        if key in seen:
            continue
        seen[key] = {
            "provider": provider,
            "author": media.get("author") or "",
            "author_url": media.get("author_url") or "",
            "page_url": media.get("page_url") or "",
            "license": media.get("license") or "",
            "license_url": media.get("license_url") or "",
        }
    return list(seen.values())


async def run_pipeline(job: Dict[str, Any], store) -> None:
    cfg: Settings = store.cfg
    job_id = job["job_id"]
    request = job["request"]
    warnings: List[str] = []
    scripts: Dict[str, Any] = {}
    assets: Dict[str, Any] = {}
    trend: Dict[str, Any] | None = None

    workdir = cfg.media_dir / "jobs" / job_id
    workdir.mkdir(parents=True, exist_ok=True)

    library = stock.StockLibrary(cfg, workdir)
    try:
        store.update(job_id, status="running", progress=4, stage="고조회수 트렌드 분석 중")
        if request.get("include_trends"):
            try:
                trend = await trends.analyze_trends(
                    {
                        "region_code": request.get("region_code", "KR"),
                        "query": request.get("trend_query") or request.get("keyword"),
                        "max_results": 6,
                        "use_llm": True,
                    },
                    cfg,
                )
                warnings.extend(trend.get("warnings") or [])
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"트렌드 분석을 건너뛰었습니다({type(exc).__name__}).")
        store.update(job_id, progress=16, stage="트렌드에 맞춘 대본 작성 중", trend=trend)

        scripts = await generate_scripts(request, trend, cfg)
        store.update(job_id, progress=28, stage="대본 완성 · 장면 설계", scripts=scripts)

        languages: List[str] = request["languages"]
        duration = int(request["duration"])
        per_lang = 68.0 / max(len(languages), 1)

        # Optional: one LLM call sharpens the English B-roll tags for every language.
        extra_tags: List[str] = []
        try:
            extra_tags = await scene_planner.llm_visual_keywords(
                scripts[languages[0]], languages[0], request.get("topic"), cfg
            )
        except Exception:  # noqa: BLE001
            extra_tags = []

        if not (cfg.pexels_api_key or cfg.pixabay_api_key):
            warnings.append(
                "Pexels/Pixabay API 키가 없어 Openverse·Wikimedia 사진과 생성 카드로 B-roll을 채웠습니다. "
                "키를 넣으면 실제 HD 세로 영상 클립으로 렌더링됩니다."
            )

        for index, language in enumerate(languages):
            base = 28 + per_lang * index
            script = scripts[language]
            voice = voice_for(language, request.get("voice_tone"))
            store.update(
                job_id,
                progress=int(base + 4),
                stage=f"{language_label(language)} 나레이션 생성 중",
            )
            asset: Dict[str, Any] = {
                "language": language,
                "language_name": language_label(language),
                "voice": voice,
                "audio_path": None,
                "video_path": None,
                "poster_path": None,
                "duration_sec": None,
                "tts_used": False,
                "rendered": False,
                "note": None,
            }
            audio_path, timings, total, used_tts = await tts.build_narration(
                script["narration"],
                language,
                voice,
                workdir,
                language,
                duration,
                cfg,
            )
            asset["duration_sec"] = round(total, 1)
            asset["tts_used"] = used_tts
            if not used_tts:
                asset["note"] = "TTS를 사용할 수 없어 무음 트랙으로 제작했습니다."

            if request.get("render_audio", True) or request.get("render_video", True):
                mp3_path = workdir / f"{language}.mp3"
                if _to_mp3(audio_path, mp3_path, cfg):
                    asset["audio_path"] = f"jobs/{job_id}/{mp3_path.name}"
                elif audio_path.exists():
                    asset["audio_path"] = f"jobs/{job_id}/{audio_path.name}"
                asset["audio_duration_sec"] = round(total, 1)

            store.update(
                job_id,
                progress=int(base + per_lang * 0.55),
                stage=f"{language_label(language)} 음성 완성 · 장면 분할",
            )

            planned = scene_planner.plan_scenes(
                script,
                timings,
                language,
                topic=request.get("topic"),
                keyword=request.get("keyword"),
                total_seconds=total,
                max_scene_seconds=cfg.max_scene_seconds,
                llm_keywords=extra_tags,
            )
            if planned:
                script["visuals"] = [stock.public_scene(scene) for scene in planned]
                scripts[language] = script
                store.update(job_id, scripts=dict(scripts))

            if request.get("render_video", True) and planned:
                def _progress(done: int, count: int, scene: Dict[str, Any], _lang=language) -> None:
                    store.update(
                        job_id,
                        progress=int(base + per_lang * (0.55 + 0.25 * done / max(count, 1))),
                        stage=f"{language_label(_lang)} B-roll 준비 중 ({done}/{count})",
                    )

                summary = await library.prepare(planned, on_scene=_progress)
                asset["scenes"] = [stock.public_scene(scene) for scene in planned]
                asset["broll"] = summary
                asset["credits"] = _credits(planned)
                generated = summary.get("card", 0)
                if generated and generated < len(planned):
                    asset["note"] = (
                        (asset["note"] + " ") if asset["note"] else ""
                    ) + f"{generated}개 장면은 검색 결과가 없어 생성 카드로 채웠습니다."
                elif generated and generated == len(planned):
                    asset["note"] = (
                        (asset["note"] + " ") if asset["note"] else ""
                    ) + "B-roll 검색 결과가 없어 모든 장면을 생성 카드로 채웠습니다."
            else:
                planned = []

            store.update(
                job_id,
                progress=int(base + per_lang * 0.82),
                stage=f"{language_label(language)} 9:16 영상 렌더링 중",
            )

            if request.get("render_video", True):
                ass_name = f"{language}.ass"
                (workdir / ass_name).write_text(
                    render.build_ass(script, timings, language, total, cfg), encoding="utf-8"
                )
                video_path = workdir / f"{language}.mp4"
                ok = render.render_video(
                    audio_path, ass_name, video_path, total, workdir, cfg, scenes=planned
                )
                if ok:
                    asset["video_path"] = f"jobs/{job_id}/{video_path.name}"
                    asset["rendered"] = True
                    poster = workdir / f"{language}.jpg"
                    if render.render_poster(video_path, poster, cfg):
                        asset["poster_path"] = f"jobs/{job_id}/{poster.name}"
                else:
                    asset["note"] = (
                        (asset["note"] + " ") if asset["note"] else ""
                    ) + "영상 렌더링(ffmpeg)을 사용할 수 없어 대본과 음성만 제공합니다."
                    warnings.append(
                        f"{language_label(language)} MP4 렌더링에 실패했습니다. 서버의 ffmpeg를 확인하세요."
                    )
                (workdir / ass_name).unlink(missing_ok=True)

            tts.cleanup_intermediate(workdir, language)
            (workdir / f"{language}.wav").unlink(missing_ok=True)
            assets[language] = asset
            store.update(
                job_id,
                progress=int(base + per_lang * 0.98),
                stage=f"{language_label(language)} 완료",
                assets=dict(assets),
            )

        store.update(
            job_id,
            status="done",
            progress=100,
            stage="완료",
            assets=assets,
            warnings=warnings,
            finished_at=_now(),
        )
    except Exception as exc:  # noqa: BLE001
        store.update(
            job_id,
            status="error",
            stage="실패",
            error=f"{type(exc).__name__}: {exc}",
            warnings=warnings,
            finished_at=_now(),
        )
    finally:
        await library.aclose()


def _to_mp3(source: Path, target: Path, cfg: Settings) -> bool:
    cmd = [
        cfg.ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source),
        "-c:a",
        "libmp3lame",
        "-b:a",
        "96k",
        "-ar",
        "44100",
        str(target),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and target.exists()
