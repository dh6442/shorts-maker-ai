"""In-memory job store with a small thread pool (no Redis needed)."""
from __future__ import annotations

import asyncio
import copy
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from .config import Settings
from .pipeline import run_pipeline


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    def __init__(self, cfg: Settings):
        self.cfg = cfg
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(
            max_workers=cfg.job_workers, thread_name_prefix="shorts-job"
        )
        self.cleanup_stale()

    # ------------------------------------------------------------------
    def create(self, request: Dict[str, Any]) -> Dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        job = {
            "job_id": job_id,
            "status": "queued",
            "progress": 0,
            "stage": "대기 중",
            "created_at": _now(),
            "updated_at": _now(),
            "request": request,
            "trend": None,
            "scripts": {},
            "assets": {},
            "warnings": [],
            "error": None,
        }
        with self.lock:
            self.jobs[job_id] = job
            self._prune_locked()
        return copy.deepcopy(job)

    def submit(self, job_id: str) -> None:
        job = self.get(job_id)
        if not job:
            return
        self.executor.submit(self._run, job)

    def _run(self, job: Dict[str, Any]) -> None:
        try:
            asyncio.run(run_pipeline(job, self))
        except Exception as exc:  # noqa: BLE001 - worker thread must not die silently
            self.update(
                job["job_id"],
                status="error",
                stage="실패",
                error=f"{type(exc).__name__}: {exc}",
            )

    # ------------------------------------------------------------------
    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            job = self.jobs.get(job_id)
            return copy.deepcopy(job) if job else None

    def update(self, job_id: str, **fields: Any) -> None:
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            job.update(fields)
            job["updated_at"] = _now()

    def delete(self, job_id: str) -> bool:
        with self.lock:
            job = self.jobs.pop(job_id, None)
        if job:
            shutil.rmtree(self.cfg.media_dir / "jobs" / job_id, ignore_errors=True)
        return bool(job)

    # ------------------------------------------------------------------
    def _prune_locked(self) -> None:
        if len(self.jobs) <= self.cfg.max_jobs:
            return
        finished = [
            job
            for job in self.jobs.values()
            if job["status"] in {"done", "error"}
        ]
        finished.sort(key=lambda job: job.get("created_at", ""))
        for job in finished[: max(1, len(self.jobs) - self.cfg.max_jobs)]:
            self.jobs.pop(job["job_id"], None)
            shutil.rmtree(self.cfg.media_dir / "jobs" / job["job_id"], ignore_errors=True)

    def cleanup_stale(self) -> None:
        """Remove media of jobs older than KEEP_JOBS_HOURS (free-tier disk hygiene)."""
        jobs_dir: Path = self.cfg.media_dir / "jobs"
        if not jobs_dir.exists():
            return
        cutoff = time.time() - self.cfg.keep_jobs_hours * 3600
        for child in jobs_dir.iterdir():
            try:
                if child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                continue

    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)


def public_job(job: Dict[str, Any], base_url: str) -> Dict[str, Any]:
    """Attach absolute, downloadable URLs to a job snapshot."""
    data = copy.deepcopy(job)
    base = base_url.rstrip("/")
    job_id = data.get("job_id") or "job"
    for language, asset in (data.get("assets") or {}).items():
        for key in ("audio_path", "video_path", "poster_path"):
            path = asset.get(key)
            if path:
                asset[key.replace("_path", "_url")] = f"{base}/media/{path}"
                asset[key.replace("_path", "_download_url")] = f"{base}/api/media/download/{path}"
        if asset.get("video_path"):
            asset["video_filename"] = f"shorts-maker-{job_id}-{language}.mp4"
        if asset.get("audio_path"):
            suffix = Path(asset["audio_path"]).suffix or ".mp3"
            asset["audio_filename"] = f"shorts-maker-{job_id}-{language}{suffix}"
        asset["download_hint"] = (
            "휴대폰 다운로드 폴더에 저장됩니다."
            if asset.get("video_download_url")
            else None
        )
    return data
