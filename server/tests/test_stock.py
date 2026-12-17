"""Stock B-roll tests: provider chain, API payload parsing, attribution."""
from __future__ import annotations

from app import stock
from app.config import Settings


def _cfg(**kwargs) -> Settings:
    cfg = Settings()
    for key, value in kwargs.items():
        setattr(cfg, key, value)
    return cfg


def test_provider_chain_without_keys_uses_free_sources():
    chain = stock.provider_chain(_cfg())
    assert chain == ["openverse", "wikimedia"]


def test_provider_chain_prefers_paid_keys_when_present():
    assert stock.provider_chain(_cfg(pexels_api_key="p"))[0] == "pexels"
    assert stock.provider_chain(_cfg(pixabay_api_key="k"))[0] == "pixabay"
    chain = stock.provider_chain(_cfg(pexels_api_key="p", pixabay_api_key="k"))
    assert chain[:2] == ["pexels", "pixabay"]
    assert "openverse" in chain and "wikimedia" in chain


def test_provider_chain_honours_explicit_override():
    cfg = _cfg(pexels_api_key="p", stock_providers="openverse,garbage,wikimedia")
    assert stock.provider_chain(cfg) == ["openverse", "wikimedia"]


def test_parse_pexels_videos_picks_portrait_hd():
    payload = {
        "videos": [
            {
                "duration": 12,
                "url": "https://www.pexels.com/video/1",
                "user": {"name": "Ana", "url": "https://pexels.com/@ana"},
                "video_files": [
                    {"link": "https://v/landscape.mp4", "width": 1920, "height": 1080},
                    {"link": "https://v/sd.mp4", "width": 540, "height": 960},
                    {"link": "https://v/hd.mp4", "width": 1080, "height": 1920},
                ],
            }
        ]
    }
    items = stock.parse_pexels_videos(payload)
    assert len(items) == 1
    item = items[0]
    assert item["url"] == "https://v/hd.mp4"
    assert item["kind"] == "video"
    assert item["provider"] == "pexels"
    assert item["author"] == "Ana"
    assert "Pexels" in item["license"]


def test_parse_pexels_videos_skips_landscape_only():
    payload = {"videos": [{"video_files": [{"link": "https://v/x.mp4", "width": 1920, "height": 1080}]}]}
    assert stock.parse_pexels_videos(payload) == []


def test_parse_pexels_photos_filters_landscape_and_small():
    payload = {
        "photos": [
            {"width": 800, "height": 1200, "photographer": "Bo", "url": "https://p/1",
             "src": {"large2x": "https://p/1.jpg"}},
            {"width": 1600, "height": 900, "photographer": "Bo", "url": "https://p/2",
             "src": {"large2x": "https://p/2.jpg"}},
            {"width": 300, "height": 500, "photographer": "Bo", "url": "https://p/3",
             "src": {"large2x": "https://p/3.jpg"}},
        ]
    }
    items = stock.parse_pexels_photos(payload)
    assert [item["url"] for item in items] == ["https://p/1.jpg"]


def test_parse_pixabay_videos_and_photos():
    videos = {
        "hits": [
            {
                "duration": 9,
                "user": "Pixel",
                "pageURL": "https://pixabay.com/videos/x-1/",
                "videos": {
                    "large": {"url": "https://cdn/l.mp4", "width": 1080, "height": 1920},
                    "medium": {"url": "https://cdn/m.mp4", "width": 720, "height": 1280},
                },
            }
        ]
    }
    parsed = stock.parse_pixabay_videos(videos)
    assert parsed[0]["url"] == "https://cdn/l.mp4"
    assert parsed[0]["provider"] == "pixabay"
    assert parsed[0]["author"] == "Pixel"

    photos = {
        "hits": [
            {"imageWidth": 1080, "imageHeight": 1920, "largeImageURL": "https://cdn/p.jpg", "user": "U", "pageURL": "x"},
            {"imageWidth": 1920, "imageHeight": 1080, "largeImageURL": "https://cdn/land.jpg", "user": "U", "pageURL": "y"},
        ]
    }
    assert [item["url"] for item in stock.parse_pixabay_photos(photos)] == ["https://cdn/p.jpg"]


def test_parse_openverse_keeps_portrait_and_attribution():
    payload = {
        "results": [
            {"url": "https://img/portrait.jpg", "width": 800, "height": 1200, "title": "Octopus",
             "tags": [{"name": "octopus"}], "creator": "Kim", "license": "by",
             "license_version": "4.0", "foreign_landing_url": "https://o/1",
             "license_url": "https://creativecommons.org/licenses/by/4.0/"},
            {"url": "https://img/landscape.jpg", "width": 1600, "height": 900, "title": "Wide"},
        ]
    }
    items = stock.parse_openverse(payload)
    assert len(items) == 1
    assert items[0]["provider"] == "openverse"
    assert items[0]["title"] == "Octopus"
    assert items[0]["tags"] == ["octopus"]
    assert "BY" in items[0]["license"]
    assert items[0]["license_url"].startswith("https://creativecommons.org")


def test_parse_openverse_can_allow_landscape():
    payload = {"results": [{"url": "https://img/wide.jpg", "width": 1600, "height": 900}]}
    assert stock.parse_openverse(payload) == []
    assert len(stock.parse_openverse(payload, allow_landscape=True)) == 1


def test_parse_wikimedia_filters_non_images():
    pages = {
        "1": {"imageinfo": [{"thumburl": "https://w/photo.jpg", "mime": "image/jpeg", "thumbwidth": 900,
                              "thumbheight": 1400, "extmetadata": {"Artist": {"value": "<b>Han</b>"},
                                                                    "LicenseShortName": {"value": "CC BY-SA 4.0"}},
                              "descriptionurl": "https://commons.org/1"}]},
        "2": {"imageinfo": [{"thumburl": "https://w/file.pdf", "mime": "application/pdf"}]},
    }
    items = stock.parse_wikimedia(pages)
    assert len(items) == 1
    assert items[0]["author"] == "Han"
    assert items[0]["license"] == "CC BY-SA 4.0"


def test_relevance_score_ranks_title_matches():
    candidate = {"title": "Giant pacific octopus", "tags": ["ocean", "tentacles"]}
    assert stock.relevance_score(candidate, "octopus tentacles") == 2
    assert stock.relevance_score(candidate, "space stars") == 0


def test_public_scene_hides_local_paths():
    scene = {
        "index": 0, "role": "hook", "text": "hi", "start": 0, "end": 3, "duration": 3,
        "keywords": ["octopus tentacles"], "query": "octopus", "motion": "zoom_in",
        "media": {"path": "/secret/place.jpg", "provider": "openverse", "kind": "image",
                  "author": "Kim", "license": "BY", "page_url": "https://o/1"},
    }
    public = stock.public_scene(scene)
    assert public["keywords"] == ["octopus tentacles"]
    assert public["broll"]["provider"] == "openverse"
    assert "/secret" not in str(public)


def test_ken_burns_filter_has_no_unfilled_placeholders():
    from app.render import _kenburns

    for motion in ("zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "diagonal"):
        expr = _kenburns(motion, 3.0, 30, 1080, 1920)
        assert "{" not in expr and "}" not in expr, expr
        assert "zoompan" in expr


# ---------------------------------------------------------------- library flow
import asyncio


def _scene(index: int = 0) -> dict:
    return {
        "index": index,
        "role": "body",
        "text": "문어의 심장은 세 개입니다.",
        "duration": 4.0,
        "query": "octopus tentacles ocean",
        "fallback_query": "wild animal close up",
        "query_local": "문어 심장",
        "motion": "zoom_in",
    }


def _library(tmp_path, **kwargs) -> "stock.StockLibrary":
    cfg = _cfg(**kwargs)
    cfg.media_dir = tmp_path
    return stock.StockLibrary(cfg, tmp_path)


def test_fill_uses_first_provider_and_marks_used(tmp_path, monkeypatch):
    lib = _library(tmp_path, pexels_api_key="p")
    pool = [
        {"url": "https://cdn/a.mp4", "kind": "video", "provider": "pexels", "author": "A",
         "license": "Pexels License", "duration": 8.0, "width": 1080, "height": 1920},
        {"url": "https://cdn/b.mp4", "kind": "video", "provider": "pexels", "author": "B",
         "license": "Pexels License", "duration": 8.0, "width": 1080, "height": 1920},
    ]

    async def fake_search(provider, query):
        return [dict(item) for item in pool] if provider == "pexels" else []

    async def fake_download(candidate):
        path = tmp_path / "clip.mp4"
        path.write_bytes(b"0" * 40_000)
        return path

    monkeypatch.setattr(lib, "search", fake_search)
    monkeypatch.setattr(lib, "download", fake_download)
    monkeypatch.setattr(stock, "probe_media", lambda path, cfg: {"width": 1080, "height": 1920, "duration": 8.0})

    first = _scene(0)
    second = _scene(1)
    asyncio.run(lib.fill(first))
    asyncio.run(lib.fill(second))

    assert first["media"]["provider"] == "pexels"
    assert first["media"]["kind"] == "video"
    assert first["media"]["author"] == "A"
    assert second["media"]["author"] == "B", "a job must not reuse the same clip"


def test_fill_falls_back_to_card_when_search_is_empty(tmp_path, monkeypatch):
    lib = _library(tmp_path)

    async def empty_search(provider, query):
        return []

    async def fake_card(scene):
        path = tmp_path / "card.mp4"
        path.write_bytes(b"0" * 30_000)
        return path

    monkeypatch.setattr(lib, "search", empty_search)
    monkeypatch.setattr(lib, "card", fake_card)

    scene = _scene(3)
    asyncio.run(lib.fill(scene))
    assert scene["media"]["provider"] == "card"
    assert scene["media"]["license"] == "generated"


def test_prepare_reports_provider_summary(tmp_path, monkeypatch):
    lib = _library(tmp_path)

    async def fill(scene):
        scene["media"] = {"provider": "openverse", "kind": "image", "path": "/tmp/x.jpg"}
        return scene

    monkeypatch.setattr(lib, "fill", fill)
    summary = asyncio.run(lib.prepare([_scene(0), _scene(1)]))
    assert summary == {"openverse": 2}
