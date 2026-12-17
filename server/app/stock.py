"""Stock B-roll retrieval for the v0.4 multi-scene renderer.

Provider chain (first hit wins, per scene):

1. **Pexels** — `PEXELS_API_KEY`. Portrait HD video first, then portrait photo.
2. **Pixabay** — `PIXABAY_API_KEY`. Vertical video first, then vertical photo.
3. **Openverse** — no key required, CC-licensed images (great demo fallback).
4. **Wikimedia Commons** — no key required, high-resolution images.
5. **Animated scene card** — generated locally with ffmpeg, always works offline.

Every scene records where its footage came from (provider, page URL, author,
licence) so the app can show proper credits. Downloads are cached on disk, so
the same query reused by five languages is fetched once.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import httpx

from .config import Settings, settings as default_settings

USER_AGENT = "shorts-maker-ai/0.4 (+https://github.com/dh6442/shorts-maker-ai)"
SEARCH_TTL = 7 * 24 * 3600
MIN_IMAGE_WIDTH = 520
MIN_VIDEO_SECONDS = 1.2

PEXELS_VIDEOS = "https://api.pexels.com/videos/search"
PEXELS_PHOTOS = "https://api.pexels.com/v1/search"
PIXABAY_VIDEOS = "https://pixabay.com/api/videos/"
PIXABAY_PHOTOS = "https://pixabay.com/api/"
OPENVERSE_IMAGES = "https://api.openverse.org/v1/images/"
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"

CARD_PALETTES = [
    ("0x091320", "0x1B4A78", "0x0E2233"),
    ("0x140A24", "0x5A2E86", "0x1B0F2E"),
    ("0x04211C", "0x1C7A5E", "0x08241F"),
    ("0x2A0E12", "0x8C3A2A", "0x220D10"),
    ("0x0B1A2E", "0x2E6EA6", "0x0A1726"),
    ("0x1A1A0A", "0x6E6A24", "0x15150A"),
]

LICENSE_URLS = {
    "pexels": "https://www.pexels.com/license/",
    "pixabay": "https://pixabay.com/service/license-summary/",
}


def _hash(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]


def provider_chain(cfg: Settings) -> List[str]:
    """Ordered providers to try for a scene."""
    configured = [
        part.strip().lower()
        for part in (getattr(cfg, "stock_providers", "") or "").split(",")
        if part.strip()
    ]
    chain: List[str] = []
    for name in configured or ["pexels", "pixabay", "openverse", "wikimedia"]:
        if name == "pexels" and not cfg.pexels_api_key:
            continue
        if name == "pixabay" and not cfg.pixabay_api_key:
            continue
        if name not in {"pexels", "pixabay", "openverse", "wikimedia"}:
            continue
        chain.append(name)
    return chain


def _orientation_ok(width: int, height: int) -> bool:
    return height >= width


def _best_pexels_video(files: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    portrait = [
        item
        for item in files
        if item.get("link") and (item.get("height") or 0) >= (item.get("width") or 0)
    ]
    if not portrait:
        return None
    hd = [item for item in portrait if (item.get("height") or 0) >= 1280]
    pool = hd or portrait
    pool.sort(key=lambda item: (item.get("height") or 0))
    return pool[0]


def parse_pexels_videos(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for video in (payload or {}).get("videos") or []:
        file = _best_pexels_video(video.get("video_files") or [])
        if not file:
            continue
        user = video.get("user") or {}
        out.append(
            {
                "url": file["link"],
                "kind": "video",
                "provider": "pexels",
                "width": int(file.get("width") or 0),
                "height": int(file.get("height") or 0),
                "duration": float(video.get("duration") or 6.0),
                "author": user.get("name") or "Pexels contributor",
                "author_url": user.get("url") or "",
                "page_url": video.get("url") or "",
                "license": "Pexels License",
                "license_url": LICENSE_URLS["pexels"],
            }
        )
    return out


def parse_pexels_photos(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for photo in (payload or {}).get("photos") or []:
        src = photo.get("src") or {}
        width = int(photo.get("width") or 0)
        height = int(photo.get("height") or 0)
        if not _orientation_ok(width, height) or width < MIN_IMAGE_WIDTH:
            continue
        url = src.get("large2x") or src.get("original") or src.get("large") or ""
        if not url:
            continue
        out.append(
            {
                "url": url,
                "kind": "image",
                "provider": "pexels",
                "width": width,
                "height": height,
                "duration": 0.0,
                "author": photo.get("photographer") or "Pexels contributor",
                "author_url": photo.get("photographer_url") or "",
                "page_url": photo.get("url") or "",
                "license": "Pexels License",
                "license_url": LICENSE_URLS["pexels"],
            }
        )
    return out


def parse_pixabay_videos(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for hit in (payload or {}).get("hits") or []:
        videos = hit.get("videos") or {}
        for key in ("large", "medium", "small"):
            item = videos.get(key) or {}
            url = item.get("url")
            if not url:
                continue
            width = int(item.get("width") or 0)
            height = int(item.get("height") or 0)
            if not _orientation_ok(width, height):
                continue
            out.append(
                {
                    "url": url,
                    "kind": "video",
                    "provider": "pixabay",
                    "width": width,
                    "height": height,
                    "duration": float(hit.get("duration") or 6.0),
                    "author": hit.get("user") or "Pixabay contributor",
                    "author_url": f"https://pixabay.com/users/{hit.get('user')}/" if hit.get("user") else "",
                    "page_url": hit.get("pageURL") or "",
                    "license": "Pixabay Content License",
                    "license_url": LICENSE_URLS["pixabay"],
                }
            )
            break
    return out


def parse_pixabay_photos(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for hit in (payload or {}).get("hits") or []:
        width = int(hit.get("imageWidth") or 0)
        height = int(hit.get("imageHeight") or 0)
        if not _orientation_ok(width, height) or width < MIN_IMAGE_WIDTH:
            continue
        url = hit.get("largeImageURL") or hit.get("webformatURL") or ""
        if not url:
            continue
        out.append(
            {
                "url": url,
                "kind": "image",
                "provider": "pixabay",
                "width": width,
                "height": height,
                "duration": 0.0,
                "author": hit.get("user") or "Pixabay contributor",
                "author_url": f"https://pixabay.com/users/{hit.get('user')}/" if hit.get("user") else "",
                "page_url": hit.get("pageURL") or "",
                "license": "Pixabay Content License",
                "license_url": LICENSE_URLS["pixabay"],
            }
        )
    return out


def parse_openverse(payload: Dict[str, Any], allow_landscape: bool = False) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for item in (payload or {}).get("results") or []:
        url = item.get("url") or ""
        width = int(item.get("width") or 0)
        height = int(item.get("height") or 0)
        if not url or not url.lower().startswith("http"):
            continue
        if width and width < MIN_IMAGE_WIDTH:
            continue
        if width and height and width > height * 1.15 and not allow_landscape:
            continue  # landscape crops badly into 9:16
        license_name = str(item.get("license") or "cc").upper()
        out.append(
            {
                "url": url,
                "kind": "image",
                "provider": "openverse",
                "width": width,
                "height": height,
                "duration": 0.0,
                "title": item.get("title") or "",
                "tags": [
                    str(tag.get("name") if isinstance(tag, dict) else tag)
                    for tag in (item.get("tags") or [])
                ][:8],
                "author": item.get("creator") or "Openverse contributor",
                "author_url": item.get("creator_url") or "",
                "page_url": item.get("foreign_landing_url") or "",
                "license": license_name + (" " + str(item.get("license_version")) if item.get("license_version") else ""),
                "license_url": item.get("license_url") or "",
            }
        )
    return out


def parse_wikimedia(pages: Any, thumb_width: int = 1200) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    iterator = pages.values() if isinstance(pages, dict) else (pages or [])
    for page in iterator:
        info = (page.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url") or ""
        mime = str(info.get("mime") or "")
        if not url or mime not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        width = int(info.get("thumbwidth") or info.get("width") or 0)
        height = int(info.get("thumbheight") or info.get("height") or 0)
        if width < MIN_IMAGE_WIDTH:
            continue
        meta = info.get("extmetadata") or {}
        author = re.sub(r"<[^>]+>", "", str((meta.get("Artist") or {}).get("value") or ""))[:60]
        out.append(
            {
                "url": url,
                "kind": "image",
                "provider": "wikimedia",
                "width": width,
                "height": height,
                "duration": 0.0,
                "author": author or "Wikimedia Commons",
                "author_url": "https://commons.wikimedia.org/",
                "page_url": info.get("descriptionurl") or "",
                "license": str((meta.get("LicenseShortName") or {}).get("value") or "see file page"),
                "license_url": str((meta.get("LicenseUrl") or {}).get("value") or ""),
            }
        )
    return out


def relevance_score(candidate: Dict[str, Any], query: str) -> int:
    """How many query words show up in the title/tags of a keyless result."""
    words = [word.lower() for word in str(query or "").split() if len(word) > 2]
    if not words:
        return 0
    haystack = " ".join(
        [str(candidate.get("title") or "")] + [str(tag) for tag in candidate.get("tags") or []]
    ).lower()
    return sum(1 for word in words if word in haystack)


def probe_media(path: Path, cfg: Settings) -> Dict[str, float]:
    """width/height/duration of a local clip or image via ffprobe."""
    try:
        result = subprocess.run(
            [
                cfg.ffprobe_bin,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height:format=duration",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            return {}
        data = json.loads(result.stdout or "{}")
        stream = (data.get("streams") or [{}])[0]
        duration = float((data.get("format") or {}).get("duration") or 0.0)
        return {
            "width": float(stream.get("width") or 0),
            "height": float(stream.get("height") or 0),
            "duration": duration,
        }
    except Exception:  # noqa: BLE001
        return {}


class StockLibrary:
    """Fetches and caches one B-roll asset per scene."""

    def __init__(self, cfg: Settings, workdir: Path):
        self.cfg = cfg
        self.workdir = workdir
        self.cache = Path(cfg.media_dir) / "stock-cache"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.chain = provider_chain(cfg)
        self.used: set[str] = set()
        self._client: Optional[httpx.AsyncClient] = None
        self._sem = asyncio.Semaphore(max(1, int(getattr(cfg, "stock_concurrency", 3))))

    # ----------------------------------------------------------------- http
    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(float(self.cfg.http_timeout)),
                follow_redirects=True,
                headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _get_json(self, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
        try:
            client = await self._http()
            response = await client.get(url, params=params or {}, headers=headers or {})
            if response.status_code != 200:
                return None
            return response.json()
        except Exception:  # noqa: BLE001
            return None

    # ------------------------------------------------------------- searching
    def _search_cache_path(self, provider: str, query: str) -> Path:
        return self.cache / f"search-{provider}-{_hash(query.lower())}.json"

    def _read_search_cache(self, provider: str, query: str) -> Optional[List[Dict[str, Any]]]:
        path = self._search_cache_path(provider, query)
        if not path.exists():
            return None
        try:
            if time.time() - path.stat().st_mtime > SEARCH_TTL:
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("candidates") or []
        except Exception:  # noqa: BLE001
            return None

    def _write_search_cache(self, provider: str, query: str, candidates: List[Dict[str, Any]]) -> None:
        try:
            self._search_cache_path(provider, query).write_text(
                json.dumps({"at": time.time(), "query": query, "candidates": candidates}),
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001
            pass

    async def _search_pexels(self, query: str, want_video: bool) -> List[Dict[str, Any]]:
        headers = {"Authorization": self.cfg.pexels_api_key}
        candidates: List[Dict[str, Any]] = []
        if want_video:
            data = await self._get_json(
                PEXELS_VIDEOS,
                {"query": query, "orientation": "portrait", "size": "medium", "per_page": 15},
                headers,
            )
            candidates.extend(parse_pexels_videos(data or {}))
        data = await self._get_json(
            PEXELS_PHOTOS,
            {"query": query, "orientation": "portrait", "size": "large", "per_page": 15},
            headers,
        )
        candidates.extend(parse_pexels_photos(data or {}))
        return candidates

    async def _search_pixabay(self, query: str, want_video: bool) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        if want_video:
            data = await self._get_json(
                PIXABAY_VIDEOS,
                {
                    "key": self.cfg.pixabay_api_key,
                    "q": query,
                    "orientation": "vertical",
                    "safesearch": "true",
                    "per_page": 20,
                },
            )
            candidates.extend(parse_pixabay_videos(data or {}))
        data = await self._get_json(
            PIXABAY_PHOTOS,
            {
                "key": self.cfg.pixabay_api_key,
                "q": query,
                "image_type": "photo",
                "orientation": "vertical",
                "safesearch": "true",
                "per_page": 20,
            },
        )
        candidates.extend(parse_pixabay_photos(data or {}))
        return candidates

    async def _search_openverse(self, query: str) -> List[Dict[str, Any]]:
        params = {
            "q": query,
            "page_size": 20,
            "license_type": "all",
            "mature": "false",
        }
        data = await self._get_json(OPENVERSE_IMAGES, {**params, "aspect_ratio": "tall"})
        candidates = parse_openverse(data or {})
        if candidates:
            return candidates
        # Nothing portrait-shaped: accept landscape too, the renderer crops centre.
        data = await self._get_json(OPENVERSE_IMAGES, params)
        return parse_openverse(data or {}, allow_landscape=True)

    async def _search_wikimedia(self, query: str) -> List[Dict[str, Any]]:
        data = await self._get_json(
            WIKIMEDIA_API,
            {
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": f"filetype:bitmap {query}",
                "srnamespace": 6,
                "srlimit": 12,
            },
        )
        titles = [
            item.get("title")
            for item in ((data or {}).get("query") or {}).get("search") or []
            if item.get("title")
        ]
        if not titles:
            return []
        info = await self._get_json(
            WIKIMEDIA_API,
            {
                "action": "query",
                "format": "json",
                "titles": "|".join(titles[:8]),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": 1200,
            },
        )
        pages = ((info or {}).get("query") or {}).get("pages") or {}
        return parse_wikimedia(pages)

    async def search(self, provider: str, query: str) -> List[Dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        cached = self._read_search_cache(provider, query)
        if cached is not None:
            return cached
        want_video = bool(getattr(self.cfg, "stock_video_enabled", True))
        try:
            if provider == "pexels":
                candidates = await self._search_pexels(query, want_video)
            elif provider == "pixabay":
                candidates = await self._search_pixabay(query, want_video)
            elif provider == "openverse":
                candidates = await self._search_openverse(query)
            elif provider == "wikimedia":
                candidates = await self._search_wikimedia(query)
            else:
                candidates = []
        except Exception:  # noqa: BLE001
            candidates = []
        # Videos first when enabled: real motion beats a still with Ken Burns.
        # Within each kind, the provider's own relevance order is preserved and
        # keyless results that mention the query in title/tags float up.
        scores = [relevance_score(item, query) for item in candidates]
        if any(scores):
            matched = [item for item, score in zip(candidates, scores) if score]
            candidates = matched or candidates
        candidates.sort(
            key=lambda item: (
                0 if item.get("kind") == "video" else 1,
                -relevance_score(item, query),
            )
        )
        self._write_search_cache(provider, query, candidates)
        return candidates

    # ------------------------------------------------------------ downloading
    def _download_path(self, url: str, kind: str) -> Path:
        suffix = ".mp4" if kind == "video" else ".jpg"
        guessed = Path(url.split("?")[0]).suffix.lower()
        if guessed in {".mp4", ".mov", ".webm"}:
            suffix = guessed
        elif guessed in {".jpg", ".jpeg", ".png", ".webp"}:
            suffix = guessed
        return self.cache / f"file-{_hash(url)}{suffix}"
    async def download(self, candidate: Dict[str, Any]) -> Optional[Path]:
        path = self._download_path(candidate["url"], candidate.get("kind", "image"))
        if path.exists() and path.stat().st_size > 20_000:
            return path
        max_bytes = int(getattr(self.cfg, "stock_max_bytes", 45_000_000))
        try:
            client = await self._http()
            async with client.stream("GET", candidate["url"]) as response:
                if response.status_code != 200:
                    return None
                written = 0
                partial = path.with_suffix(path.suffix + ".part")
                with partial.open("wb") as handle:
                    async for chunk in response.aiter_bytes(65536):
                        written += len(chunk)
                        if written > max_bytes:
                            handle.close()
                            partial.unlink(missing_ok=True)
                            return None
                        handle.write(chunk)
                if written < 20_000:
                    partial.unlink(missing_ok=True)
                    return None
                partial.replace(path)
            return path
        except Exception:  # noqa: BLE001
            return None

    # ----------------------------------------------------------- card fallback
    async def card(self, scene: Dict[str, Any]) -> Optional[Path]:
        """Offline fallback: an animated gradient card with a slow drift."""
        duration = max(2.5, min(float(scene.get("duration") or 5.0), 12.0))
        index = int(scene.get("index", 0))
        palette = CARD_PALETTES[index % len(CARD_PALETTES)]
        direction = 0 if index % 2 == 0 else 1
        key = "-".join(palette) + f"-{duration:.1f}-{direction}"
        path = self.cache / f"card-{_hash(key)}.mp4"
        if path.exists() and path.stat().st_size > 20_000:
            return path
        width, height, fps = self.cfg.render_width, self.cfg.render_height, self.cfg.render_fps
        x1, y1 = (width, height) if direction == 0 else (0, height)
        source = (
            f"gradients=s={width}x{height}:c0={palette[0]}:c1={palette[1]}:c2={palette[2]}"
            f":x0=0:y0=0:x1={x1}:y1={y1}:d={duration:.2f}:r={fps}:speed=0.035"
        )
        cmd = [
            self.cfg.ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            source,
            "-vf",
            (
                "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.18:t=fill,"
                "noise=alls=6:allf=t+u,format=yuv420p"
            ),
            "-t",
            f"{duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-r",
            str(fps),
            str(path),
        ]
        try:
            await asyncio.to_thread(
                subprocess.run, cmd, capture_output=True, text=True, timeout=120
            )
        except Exception:  # noqa: BLE001
            return None
        return path if path.exists() and path.stat().st_size > 10_000 else None

    # -------------------------------------------------------------- per scene
    async def _candidates_for(self, provider: str, scene: Dict[str, Any]) -> List[Dict[str, Any]]:
        primary = (scene.get("query") or "").strip()
        words = primary.split()
        variants: List[str] = []
        if provider in {"openverse", "wikimedia"}:
            # Keyless full-text search matches far better with two words than with
            # a four-word stock phrase (long queries often return nothing).
            if len(words) >= 2:
                variants.append(" ".join(words[:2]))
            if words:
                variants.append(words[0])
            if primary:
                variants.append(primary)
        else:
            if primary:
                variants.append(primary)
            if len(words) > 2:
                variants.append(" ".join(words[:2]))
            if len(words) > 1:
                variants.append(words[0])
        if scene.get("fallback_query"):
            variants.append(str(scene["fallback_query"]))
        if provider in {"openverse", "wikimedia"} and scene.get("query_local"):
            variants.append(str(scene["query_local"]))
        seen: set[str] = set()
        for query in variants:
            key = query.lower().strip()
            if not key or key in seen:
                continue
            seen.add(key)
            candidates = await self.search(provider, query)
            if candidates:
                return candidates
        return []

    async def fill(self, scene: Dict[str, Any]) -> Dict[str, Any]:
        async with self._sem:
            for provider in self.chain:
                candidates = await self._candidates_for(provider, scene)
                if not candidates:
                    continue
                start = 0  # ranked order: most relevant shot first
                for offset in range(min(len(candidates), 8)):
                    candidate = candidates[(start + offset) % len(candidates)]
                    if candidate["url"] in self.used:
                        continue
                    # Reserve before the awaited download so parallel scenes
                    # never pick the same clip.
                    self.used.add(candidate["url"])
                    path = await self.download(candidate)
                    if not path:
                        self.used.discard(candidate["url"])
                        continue
                    info = await asyncio.to_thread(probe_media, path, self.cfg)
                    width = int(info.get("width") or candidate.get("width") or 0)
                    height = int(info.get("height") or candidate.get("height") or 0)
                    if candidate.get("kind") == "image" and width and width < MIN_IMAGE_WIDTH:
                        self.used.discard(candidate["url"])
                        continue
                    if candidate.get("kind") == "video":
                        seconds = float(info.get("duration") or candidate.get("duration") or 0)
                        if 0 < seconds < MIN_VIDEO_SECONDS:
                            self.used.discard(candidate["url"])
                            continue
                    scene["media"] = {
                        "path": str(path),
                        "kind": candidate.get("kind", "image"),
                        "provider": provider,
                        "width": width,
                        "height": height,
                        "source_seconds": float(info.get("duration") or 0),
                        "author": candidate.get("author") or "",
                        "author_url": candidate.get("author_url") or "",
                        "page_url": candidate.get("page_url") or "",
                        "license": candidate.get("license") or "",
                        "license_url": candidate.get("license_url") or "",
                    }
                    return scene
            path = await self.card(scene)
            if path:
                scene["media"] = {
                    "path": str(path),
                    "kind": "video",
                    "provider": "card",
                    "width": self.cfg.render_width,
                    "height": self.cfg.render_height,
                    "source_seconds": float(scene.get("duration") or 6.0),
                    "author": "SHORTS MAKER AI",
                    "author_url": "",
                    "page_url": "",
                    "license": "generated",
                    "license_url": "",
                }
            return scene

    async def prepare(self, scenes: List[Dict[str, Any]], on_scene=None) -> Dict[str, int]:
        """Fill ``scene['media']`` for every scene, in parallel."""
        done = 0
        total = max(len(scenes), 1)

        async def one(scene: Dict[str, Any]) -> None:
            nonlocal done
            await self.fill(scene)
            done += 1
            if on_scene:
                try:
                    on_scene(done, total, scene)
                except Exception:  # noqa: BLE001
                    pass

        await asyncio.gather(*(one(scene) for scene in scenes))
        summary: Dict[str, int] = {}
        for scene in scenes:
            provider = (scene.get("media") or {}).get("provider") or "none"
            summary[provider] = summary.get(provider, 0) + 1
        return summary


def public_scene(scene: Dict[str, Any]) -> Dict[str, Any]:
    """Scene fields safe to send to the app (no local paths)."""
    media = scene.get("media") or {}
    return {
        "index": scene.get("index"),
        "role": scene.get("role"),
        "text": scene.get("text"),
        "start": scene.get("start"),
        "end": scene.get("end"),
        "duration": scene.get("duration"),
        "part": scene.get("part", 0),
        "parts": scene.get("parts", 1),
        "keywords": scene.get("keywords") or [],
        "query": scene.get("query") or "",
        "query_local": scene.get("query_local") or "",
        "motion": scene.get("motion"),
        "motion_label": scene.get("motion_label"),
        "broll": {
            "provider": media.get("provider") or "",
            "kind": media.get("kind") or "",
            "author": media.get("author") or "",
            "author_url": media.get("author_url") or "",
            "page_url": media.get("page_url") or "",
            "license": media.get("license") or "",
            "license_url": media.get("license_url") or "",
        }
        if media
        else None,
    }
