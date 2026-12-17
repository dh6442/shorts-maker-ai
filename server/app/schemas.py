"""Request/response models for the public API."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from .languages import SUPPORTED_LANGUAGES, parse_duration


class TrendRequest(BaseModel):
    region_code: str = Field(default="KR", max_length=8)
    category: Optional[str] = Field(default=None, max_length=32)
    query: Optional[str] = Field(default=None, max_length=120)
    max_results: int = Field(default=6, ge=1, le=12)
    use_llm: bool = True

    @field_validator("region_code")
    @classmethod
    def _region(cls, value: str) -> str:
        value = (value or "KR").strip().upper()
        return value if len(value) == 2 and value.isalpha() else "KR"


class GenerateRequest(BaseModel):
    topic: str = Field(default="auto", max_length=80)
    keyword: Optional[str] = Field(default=None, max_length=160)
    duration: int | str = 45
    languages: List[str] = Field(default_factory=lambda: ["ko"])
    voice_tone: str = Field(default="soft_woman", max_length=40)
    style: str = Field(default="informative", max_length=20)
    include_trends: bool = True
    trend_query: Optional[str] = Field(default=None, max_length=120)
    region_code: str = Field(default="KR", max_length=8)
    render_video: bool = True
    render_audio: bool = True

    @field_validator("languages")
    @classmethod
    def _languages(cls, values: List[str]) -> List[str]:
        cleaned: List[str] = []
        for value in values or []:
            code = str(value).strip().lower()
            if code in SUPPORTED_LANGUAGES and code not in cleaned:
                cleaned.append(code)
        if not cleaned:
            raise ValueError(
                "languages must contain at least one of: " + ", ".join(SUPPORTED_LANGUAGES)
            )
        return cleaned[:5]

    @field_validator("duration")
    @classmethod
    def _duration(cls, value) -> int:
        return parse_duration(value)

    @field_validator("style")
    @classmethod
    def _style(cls, value: str) -> str:
        value = (value or "informative").strip().lower()
        return value if value in {"informative", "story", "list"} else "informative"

    @field_validator("region_code")
    @classmethod
    def _region(cls, value: str) -> str:
        value = (value or "KR").strip().upper()
        return value if len(value) == 2 and value.isalpha() else "KR"
