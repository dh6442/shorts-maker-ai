"""Thin LLM layer: OpenAI or Gemini, JSON answers, silent fallback."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

import httpx

from .config import Settings, settings as default_settings

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    candidates = []
    fence = _FENCE.search(text)
    if fence:
        candidates.append(fence.group(1))
    candidates.append(text)
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    return None


async def _openai_json(system: str, user: str, cfg: Settings, max_tokens: int) -> Optional[Dict[str, Any]]:
    url = f"{cfg.openai_base_url.rstrip('/')}/chat/completions"
    body = {
        "model": cfg.openai_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.7,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {cfg.openai_api_key}"}
    async with httpx.AsyncClient(timeout=cfg.http_timeout) as client:
        response = await client.post(url, json=body, headers=headers)
        response.raise_for_status()
        payload = response.json()
    text = payload["choices"][0]["message"]["content"]
    return _extract_json(text)


async def _gemini_json(system: str, user: str, cfg: Settings, max_tokens: int) -> Optional[Dict[str, Any]]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg.gemini_model}:generateContent"
    )
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    async with httpx.AsyncClient(timeout=cfg.http_timeout) as client:
        response = await client.post(url, params={"key": cfg.gemini_api_key}, json=body)
        response.raise_for_status()
        payload = response.json()
    try:
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return None
    return _extract_json(text)


async def complete_json(
    system: str,
    user: str,
    settings: Optional[Settings] = None,
    max_tokens: int = 1600,
) -> Optional[Dict[str, Any]]:
    """Return a JSON object from the configured LLM, or None. Never raises."""
    cfg = settings or default_settings
    if cfg.openai_api_key:
        try:
            result = await _openai_json(system, user, cfg, max_tokens)
            if result:
                return result
        except Exception:  # noqa: BLE001
            pass
    if cfg.gemini_api_key:
        try:
            return await _gemini_json(system, user, cfg, max_tokens)
        except Exception:  # noqa: BLE001
            return None
    return None
