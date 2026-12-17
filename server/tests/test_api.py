import time

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_five_languages():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["languages"] == ["ko", "th", "ja", "en", "es"]
    assert body["mode"] == "demo"
    assert body["capabilities"]["youtube"] is False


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
