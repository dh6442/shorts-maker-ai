"""Scene planner tests: roles, timings, keywords across all five languages."""
from __future__ import annotations

import asyncio

import pytest

from app import scenes
from app.config import Settings
from app.languages import SUPPORTED_LANGUAGES
from app.scripts import build_template_script


def _timings(lines, seconds_each=3.0, gap=0.3):
    out = []
    cursor = 0.0
    for line in lines:
        out.append((cursor, cursor + seconds_each, line))
        cursor += seconds_each + gap
    return out, cursor


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_plan_scenes_covers_written_script(language):
    script = build_template_script(language, "science", None, 45, "informative")
    timings, total = _timings(script["narration"])
    planned = scenes.plan_scenes(script, timings, language, topic="science", total_seconds=total)

    assert planned, "every language must produce scenes"
    assert planned[0]["role"] == "hook"
    assert planned[-1]["role"] == "cta"
    assert planned[0]["start"] == 0.0
    assert planned[-1]["end"] == pytest.approx(total, abs=0.05)

    for scene in planned:
        assert scene["keywords"], scene
        assert scene["query"].strip()
        assert scene["query"].isascii(), "stock APIs search in English"
        assert scene["duration"] > 0
        assert scene["motion"] in scenes.MOTIONS
        assert scene["end"] > scene["start"]

    # cuts are contiguous and never overlap
    for previous, current in zip(planned, planned[1:]):
        assert current["start"] == previous["end"]


def test_long_line_is_split_into_multiple_cuts():
    script = {
        "narration": ["훅 문장입니다.", "아주 긴 본문 문장이 하나 있습니다. " * 6, "마무리 문장입니다."],
    }
    timings = [(0.0, 2.0, script["narration"][0]), (2.3, 14.0, script["narration"][1]), (14.3, 16.0, script["narration"][2])]
    planned = scenes.plan_scenes(script, timings, "ko", topic="daily", total_seconds=16.0)
    body = [scene for scene in planned if scene["role"] == "body"]
    assert len(body) >= 2, "a 12 second line must be cut into several shots"
    assert all(scene["parts"] >= 2 for scene in body)


def test_keywords_use_the_concept_lexicon():
    script = {"narration": ["문어의 심장은 3개일까?", "그 이유는 바다에서 살아남기 위해서입니다.", "저장하고 팔로우하세요."]}
    timings, total = _timings(script["narration"])
    planned = scenes.plan_scenes(script, timings, "ko", topic="animals", total_seconds=total)
    hook_tags = " ".join(planned[0]["keywords"])
    assert "octopus" in hook_tags
    assert planned[0]["query_local"], "keyless providers get a local-language query"


def test_english_script_yields_latin_keywords():
    script = {"narration": ["Octopus hearts fascinate scientists.", "The ocean reason is simple.", "Save this video."]}
    timings, total = _timings(script["narration"])
    planned = scenes.plan_scenes(script, timings, "en", topic="animals", total_seconds=total)
    assert planned[0]["query"].isascii()
    assert any("octopus" in tag.lower() for tag in planned[0]["keywords"])


def test_empty_script_returns_no_scenes():
    assert scenes.plan_scenes({"narration": []}, [], "ko") == []


def test_plan_without_timings_estimates_but_still_tiles():
    script = build_template_script("ko", "money", None, 30, "list")
    planned = scenes.plan_scenes(script, [], "ko", topic="money", total_seconds=30)
    assert planned[0]["start"] == 0.0
    assert planned[-1]["end"] == pytest.approx(30, abs=0.05)
    for previous, current in zip(planned, planned[1:]):
        assert current["start"] == previous["end"]


def test_scene_summary_counts_providers():
    planned = [
        {"index": 0, "media": {"provider": "pexels"}},
        {"index": 1, "media": {"provider": "openverse"}},
        {"index": 2, "media": {"provider": "openverse"}},
    ]
    assert scenes.scene_summary(planned) == {"pexels": 1, "openverse": 2}


def test_llm_visual_keywords_skips_without_key():
    cfg = Settings()
    result = asyncio.run(scenes.llm_visual_keywords({"narration": ["hello"]}, "en", "auto", cfg))
    assert result == []