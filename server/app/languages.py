"""Supported languages, narration voices and small helpers."""
from __future__ import annotations

import re
from typing import Dict

# The five languages v0.3 ships with. French was removed, Thai and English added.
LANGUAGES: Dict[str, dict] = {
    "ko": {
        "name_ko": "한국어",
        "name_local": "한국어",
        "flag": "🇰🇷",
        "chars_per_sec": 5.6,
        "hashtags": ["#쇼츠", "#상식", "#정보"],
        "voices": {
            "woman": "ko-KR-SunHiNeural",
            "man": "ko-KR-InJoonNeural",
        },
    },
    "th": {
        "name_ko": "태국어",
        "name_local": "ไทย",
        "flag": "🇹🇭",
        "chars_per_sec": 11.0,
        "hashtags": ["#ช็อตส์", "#ความรู้", "#สาระน่ารู้"],
        "voices": {
            "woman": "th-TH-PremwadeeNeural",
            "man": "th-TH-NiwatNeural",
        },
    },
    "ja": {
        "name_ko": "일본어",
        "name_local": "日本語",
        "flag": "🇯🇵",
        "chars_per_sec": 5.8,
        "hashtags": ["#ショート", "#雑学", "#豆知識"],
        "voices": {
            "woman": "ja-JP-NanamiNeural",
            "man": "ja-JP-KeitaNeural",
        },
    },
    "en": {
        "name_ko": "영어",
        "name_local": "English",
        "flag": "🇺🇸",
        "chars_per_sec": 13.5,
        "hashtags": ["#shorts", "#didyouknow", "#facts"],
        "voices": {
            "woman": "en-US-AriaNeural",
            "man": "en-US-GuyNeural",
        },
    },
    "es": {
        "name_ko": "스페인어",
        "name_local": "Español",
        "flag": "🌎",
        "chars_per_sec": 13.5,
        "hashtags": ["#shorts", "#sabiasque", "#datoscuriosos"],
        "voices": {
            "woman": "es-ES-ElviraNeural",
            "man": "es-ES-AlvaroNeural",
        },
    },
}

SUPPORTED_LANGUAGES = tuple(LANGUAGES.keys())

# UI sends stable tone keys; older builds sent the Korean labels, so accept both.
TONE_ALIASES = {
    "soft_woman": "woman",
    "bright_woman": "woman",
    "calm_man": "man",
    "friendly_man": "man",
    "부드럽고 신뢰감 있는 여성": "woman",
    "밝고 생동감 있는 여성": "woman",
    "차분하고 신뢰감 있는 남성": "man",
    "친근하고 활기찬 남성": "man",
}


def normalize_tone(tone: str | None) -> str:
    if not tone:
        return "woman"
    key = str(tone).strip()
    if key in TONE_ALIASES:
        return TONE_ALIASES[key]
    if key.lower() in {"woman", "female", "f", "여성"}:
        return "woman"
    if key.lower() in {"man", "male", "m", "남성"}:
        return "man"
    return "woman"


def voice_for(language: str, tone: str | None) -> str:
    lang = LANGUAGES.get(language, LANGUAGES["ko"])
    gender = normalize_tone(tone)
    return lang["voices"][gender]


def language_label(language: str) -> str:
    return LANGUAGES.get(language, {}).get("name_ko", language)


DURATION_RE = re.compile(r"(\d{1,3})")


def parse_duration(value) -> int:
    """Accept 45, "45", "45초", "45s" and clamp to a sane shorts range."""
    if isinstance(value, (int, float)):
        seconds = int(value)
    else:
        match = DURATION_RE.search(str(value or ""))
        seconds = int(match.group(1)) if match else 45
    return max(15, min(120, seconds))


def style_label(style: str | None) -> str:
    return {
        "informative": "정보형",
        "story": "스토리형",
        "list": "리스트형",
    }.get(style or "informative", "정보형")
