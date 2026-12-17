import time

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_five_languages():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["version"] == "0.4.0"
    assert body["languages"] == ["ko", "th", "ja", "en", "es"]
    assert body["mode"] == "demo"
    caps = body["capabilities"]
    assert caps["youtube"] is False
    assert caps["pexels"] is False
    assert caps["pixabay"] is False
    assert caps["broll"] == "openverse", "keyless photo B-roll must be available"
    assert caps["broll_video"] is False


def test_trends_analyze_returns_sample_analysis():
    response = client.post("/api/trends/analyze", json={"max_results": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "demo"
    assert body["is_sample"] is True
    assert len(body["items"]) >= 4
    first = body["items"][0]
    assert first["why_high_views"], "each item must explain why it performed well"
    assert first["hook_type"]
    assert body["insights"]
    assert body["recommended_angles"]


def test_generate_sync_in_all_five_languages():
    response = client.post(
        "/api/shorts/generate",
        params={"sync": "true"},
        json={
            "topic": "science",
            "duration": "30초",
            "languages": ["ko", "th", "ja", "en", "es"],
            "style": "informative",
            "include_trends": True,
            "render_video": False,
            "render_audio": False,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "done"
    assert body["progress"] == 100
    assert set(body["scripts"].keys()) == {"ko", "th", "ja", "en", "es"}
    for code, script in body["scripts"].items():
        assert script["language"] == code
        assert len(script["narration"]) >= 3
        assert script["title"]
        assert script["hashtags"]
    # Thai and English must be real scripts, not Korean copies
    assert any("\u0e00" <= ch <= "\u0e7f" for ch in body["scripts"]["th"]["hook"])
    assert body["scripts"]["en"]["hook"].isascii()


def test_generate_rejects_unsupported_language():
    response = client.post(
        "/api/shorts/generate",
        json={"languages": ["fr"], "render_video": False, "render_audio": False},
    )
    assert response.status_code == 422


def test_async_job_is_pollable():
    response = client.post(
        "/api/shorts/generate",
        json={
            "topic": "facts",
            "languages": ["ko"],
            "duration": 30,
            "render_video": False,
            "render_audio": False,
        },
    )
    assert response.status_code == 200
    job = response.json()
    job_id = job["job_id"]
    assert job["status"] in {"queued", "running", "done"}
    deadline = time.time() + 30
    while time.time() < deadline:
        current = client.get(f"/api/shorts/jobs/{job_id}").json()
        if current["status"] in {"done", "error"}:
            break
        time.sleep(0.2)
    assert current["status"] == "done", current
    assert current["scripts"]["ko"]["narration"]


def test_missing_job_returns_404():
    assert client.get("/api/shorts/jobs/doesnotexist").status_code == 404


def test_generate_includes_scene_visuals_per_language():
    response = client.post(
        "/api/shorts/generate",
        params={"sync": "true"},
        json={
            "topic": "animals",
            "keyword": "문어의 심장",
            "duration": 45,
            "languages": ["ko", "en"],
            "style": "informative",
            "render_video": False,
            "render_audio": False,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "done"
    for code in ("ko", "en"):
        visuals = body["scripts"][code].get("visuals") or []
        assert visuals, f"{code} must expose scene B-roll cues"
        assert visuals[0]["role"] == "hook"
        assert visuals[-1]["role"] == "cta"
        assert visuals[0]["start"] == 0.0
        assert visuals[-1]["end"] > visuals[0]["end"]
        for visual in visuals:
            assert visual["keywords"], visual
            assert visual["query"].isascii(), visual
            assert visual["motion"]
    assert any("octopus" in tag for tag in body["scripts"]["ko"]["visuals"][0]["keywords"])


def test_public_job_exposes_download_urls():
    from app.jobs import public_job

    job = {
        "job_id": "abc123",
        "assets": {
            "ko": {
                "video_path": "jobs/abc123/ko.mp4",
                "audio_path": "jobs/abc123/ko.mp3",
                "video_url": None,
            }
        },
    }
    data = public_job(job, "https://api.example.com")
    asset = data["assets"]["ko"]
    assert asset["video_url"] == "https://api.example.com/media/jobs/abc123/ko.mp4"
    assert asset["video_download_url"] == "https://api.example.com/api/media/download/jobs/abc123/ko.mp4"
    assert asset["audio_download_url"] == "https://api.example.com/api/media/download/jobs/abc123/ko.mp3"
    assert asset["video_filename"] == "shorts-maker-abc123-ko.mp4"
    assert asset["audio_filename"] == "shorts-maker-abc123-ko.mp3"


def test_download_endpoint_serves_attachment_and_inline():
    from app.config import settings

    folder = settings.media_dir / "jobs" / "dljob"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "ko.mp4"
    target.write_bytes(b"\x00" * 9000)

    response = client.get("/api/media/download/jobs/dljob/ko.mp4")
    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment")
    assert "shorts-maker-ko.mp4" in disposition
    assert response.headers["content-type"] == "video/mp4"

    inline = client.get("/api/media/download/jobs/dljob/ko.mp4", params={"inline": "true"})
    assert inline.status_code == 200
    assert inline.headers["content-disposition"].startswith("inline")

    assert client.get("/api/media/download/jobs/dljob/missing.mp4").status_code == 404
    assert client.get("/api/media/download/nope/ko.mp4").status_code == 404
