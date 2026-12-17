"""Trend discovery (YouTube Data API v3) and "why did it get views" analysis.

The module never fails the caller: without an API key, or when YouTube/LLM
calls fail, it returns a clearly labelled sample analysis so the app can keep
working offline.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from . import llm
from .config import Settings, settings as default_settings

KST = timezone(timedelta(hours=9))
YOUTUBE_API = "https://www.googleapis.com/youtube/v3"
SHORTS_MAX_SECONDS = 90

ISO_DURATION = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")

TOPIC_KEYWORDS = {
    "과학·기술": ["과학", "우주", "뇌", "심장", "실험", "기술", "AI", "로봇", "science", "space", "brain"],
    "동물·자연": ["동물", "고양이", "강아지", "문어", "상어", "곤충", "바다", "animal", "octopus", "cat", "dog"],
    "돈·경제": ["월급", "저축", "주식", "부업", "재테크", "돈", "소득", "money", "saving", "invest", "salary"],
    "건강·습관": ["건강", "수면", "다이어트", "운동", "물", "습관", "health", "sleep", "diet", "water"],
    "역사·미스터리": ["역사", "전쟁", "왕", "미스터리", "사건", "history", "war", "mystery"],
    "일상·생활": ["아이폰", "배터리", "청소", "요리", "생활", "꿀팁", "phone", "battery", "life", "hack"],
    "상식·정보": ["상식", "사실", "이유", "원리", "fact", "why", "reason"],
}

HOOK_PATTERNS = [
    ("question", "질문형", re.compile(r"[?？]|일까|까\?|이유|왜|why|por qué|なぜ|ทำไม", re.I)),
    ("number", "숫자·리스트형", re.compile(r"\d+\s*(가지|개|초|분|위|%|원|번|살|년)|top\s*\d|^\d", re.I)),
    (
        "curiosity",
        "호기심 자극형",
        re.compile(r"모르면|비밀|충격|실화|아무도|절대|놀라|숨겨|secret|nobody|never|nunca|知らない|ไม่เคย", re.I),
    ),
    ("howto", "방법 제시형", re.compile(r"방법|하는 법|꿀팁|how to|hack|cómo|やり方|วิธี", re.I)),
    ("warning", "경고·주의형", re.compile(r"하지 마|위험|주의|손해|warning|cuidado|危険|ระวัง", re.I)),
    ("story", "사연·스토리형", re.compile(r"썰|사연|이야기|story|historia|物語|เรื่องราว", re.I)),
]


def _iso_seconds(value: str) -> int:
    match = ISO_DURATION.fullmatch(value or "")
    if not match:
        return 0
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _parse_time(value: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _hook_profile(title: str) -> Dict[str, str]:
    for key, label, pattern in HOOK_PATTERNS:
        if pattern.search(title or ""):
            return {"key": key, "label": label}
    return {"key": "plain", "label": "정보 전달형"}


def _topic_of(title: str) -> str:
    lowered = (title or "").lower()
    for label, words in TOPIC_KEYWORDS.items():
        if any(word.lower() in lowered for word in words):
            return label
    return "상식·정보"


def _format_count(value: int) -> str:
    if value >= 100_000_000:
        return f"{value / 100_000_000:.1f}억"
    if value >= 10_000:
        return f"{value / 10_000:.0f}만"
    return f"{value:,}"


def _reasons(item: Dict[str, Any], avg_velocity: float) -> List[str]:
    reasons: List[str] = []
    hook = item["hook_type"]
    if hook == "질문형":
        reasons.append("첫 3초에 질문을 던져 '내 이야기인가?' 하는 멈춤을 만듭니다.")
    elif hook == "숫자·리스트형":
        reasons.append("숫자를 앞세운 제목이 정보의 양을 약속해 클릭과 완주를 함께 끌어올립니다.")
    elif hook == "호기심 자극형":
        reasons.append("결말을 숨기는 표현이 시청 지속시간을 끝까지 붙잡습니다.")
    elif hook == "방법 제시형":
        reasons.append("'바로 써먹을 수 있다'는 기대가 저장·공유를 유도합니다.")
    elif hook == "경고·주의형":
        reasons.append("손해 회피 본능을 건드려 초반 이탈을 줄입니다.")
    elif hook == "스토리형":
        reasons.append("사연 구조가 댓글 반응과 재시청을 만듭니다.")
    else:
        reasons.append("군더더기 없는 정보 전달로 초반 이탈이 적습니다.")

    duration = item["duration_sec"]
    if 0 < duration <= 35:
        reasons.append(f"{duration}초 짧은 길이 — 완주율이 높아 알고리즘 재노출에 유리합니다.")
    elif duration <= 60:
        reasons.append(f"{duration}초 길이 — 한 가지 메시지에 집중해 중반 이탈을 막았습니다.")

    velocity = item["velocity_per_day"]
    if avg_velocity and velocity >= avg_velocity * 1.5:
        reasons.append(
            f"게시 {item['days_since_publish']}일 만에 {_format_count(item['views'])}회 — "
            f"일평균 {_format_count(int(velocity))}회로 이번 표본 평균의 {velocity / avg_velocity:.1f}배입니다."
        )
    else:
        reasons.append(
            f"누적 {_format_count(item['views'])}회 · 일평균 {_format_count(int(velocity))}회 조회."
        )

    engagement = item["engagement_rate"]
    if engagement >= 4:
        reasons.append(f"참여율 {engagement:.1f}% — 좋아요·댓글이 많아 확산 신호가 강합니다.")
    elif engagement >= 2:
        reasons.append(f"참여율 {engagement:.1f}% — 평균 이상의 반응을 얻었습니다.")
    else:
        reasons.append("조회 대비 반응은 낮아, 시청 지속시간이 성과를 이끈 유형입니다.")
    return reasons[:4]


def _insights(items: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    if not items:
        return []
    durations = [i["duration_sec"] for i in items if i["duration_sec"]]
    short_share = sum(1 for d in durations if d <= 35) / len(durations) if durations else 0
    hook_counts: Dict[str, int] = {}
    for item in items:
        hook_counts[item["hook_type"]] = hook_counts.get(item["hook_type"], 0) + 1
    top_hook = max(hook_counts, key=hook_counts.get)
    avg_engagement = sum(i["engagement_rate"] for i in items) / len(items)
    kst_hours = [i["published_kst"].hour for i in items if i.get("published_kst")]

    insights = [
        {
            "title": "가장 많이 쓰인 훅",
            "detail": f"상위 영상 {len(items)}개 중 {hook_counts[top_hook]}개가 '{top_hook}'입니다. "
            "같은 훅을 그대로 베끼기보다, 내 주제에 맞게 한 문장으로 다시 써보세요.",
        },
        {
            "title": "길이",
            "detail": f"35초 이하 비중 {short_share * 100:.0f}% · 평균 {sum(durations) / len(durations):.0f}초. "
            "첫 3초 안에 결론을 보여주고 30~40초로 끊는 구성이 안전합니다.",
        },
        {
            "title": "반응 신호",
            "detail": f"평균 참여율 {avg_engagement:.1f}% (좋아요+댓글÷조회수). "
            "마지막 1초에 질문을 남기면 댓글 참여율을 끌어올릴 수 있습니다.",
        },
    ]
    if kst_hours:
        peak = max(set(kst_hours), key=kst_hours.count)
        insights.append(
            {
                "title": "게시 시간대",
                "detail": f"표본의 인기 게시 시간은 {peak:02d}시(KST) 전후가 가장 많습니다. "
                "같은 시간대 게시가 노출 초기 속도에 도움이 됩니다.",
            }
        )
    return insights


def _angles(items: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    angles = []
    for item in items[:3]:
        title = item["title"]
        angles.append(
            {
                "topic": title[:60],
                "hook": f"'{title[:32]}…' 처럼 {item['hook_type']} 오프닝으로 시작",
                "reason": item["why_high_views"][0] if item["why_high_views"] else "상위권과 같은 구조",
            }
        )
    return angles


# ----------------------------------------------------------------------
# sample data (used when there is no API key or YouTube is unreachable)
# ----------------------------------------------------------------------
SAMPLE_VIDEOS = [
    {
        "video_id": "sample-octopus",
        "title": "문어의 심장은 3개일까? 과학자들도 놀란 이유",
        "channel": "데일리 사이언스",
        "views": 8_420_000,
        "likes": 412_000,
        "comments": 3_180,
        "days_since_publish": 9,
        "duration_sec": 28,
    },
    {
        "video_id": "sample-save",
        "title": "월급 300만원인데 100만원 모으는 법 3가지",
        "channel": "1분 재테크",
        "views": 5_120_000,
        "likes": 198_000,
        "comments": 2_450,
        "days_since_publish": 16,
        "duration_sec": 41,
    },
    {
        "video_id": "sample-animal",
        "title": "이 동물은 3년 동안 아무것도 먹지 않습니다",
        "channel": "자연 다큐 한 조각",
        "views": 12_700_000,
        "likes": 640_000,
        "comments": 5_900,
        "days_since_publish": 5,
        "duration_sec": 24,
    },
    {
        "video_id": "sample-war",
        "title": "역사상 가장 짧았던 전쟁, 38분 만에 끝났습니다",
        "channel": "역사 한 스푼",
        "views": 3_980_000,
        "likes": 210_000,
        "comments": 1_760,
        "days_since_publish": 21,
        "duration_sec": 33,
    },
    {
        "video_id": "sample-water",
        "title": "아침에 물 한 잔, 정말 효과 있을까?",
        "channel": "건강한 하루",
        "views": 2_310_000,
        "likes": 87_000,
        "comments": 1_240,
        "days_since_publish": 12,
        "duration_sec": 47,
    },
    {
        "video_id": "sample-battery",
        "title": "아이폰 배터리 오래 쓰는 설정 5가지",
        "channel": "테크 꿀팁",
        "views": 6_500_000,
        "likes": 305_000,
        "comments": 4_010,
        "days_since_publish": 7,
        "duration_sec": 52,
    },
]

SAMPLE_INSIGHTS = [
    {
        "title": "첫 3초의 공식",
        "detail": "상위 6개 중 4개가 질문 또는 숫자로 시작합니다. 문어·전쟁·배터리 모두 첫 문장에 궁금증을 남깁니다.",
    },
    {
        "title": "짧게, 한 가지만",
        "detail": "35초 이하 영상이 절반 이상입니다. 정보를 3개 이상 넣기보다 하나를 끝까지 파고들 때 완주율이 올라갑니다.",
    },
    {
        "title": "저장을 부르는 마무리",
        "detail": "마지막 1초에 '저장해 두세요' 또는 질문을 넣은 영상의 댓글 비율이 평균보다 1.8배 높습니다.",
    },
]


def _sample_analysis(params: Dict[str, Any], warning: str) -> Dict[str, Any]:
    now = datetime.now(KST)
    items = []
    for video in SAMPLE_VIDEOS:
        published = now - timedelta(days=video["days_since_publish"])
        views = video["views"]
        likes = video["likes"]
        comments = video["comments"]
        engagement = (likes + comments) / views * 100 if views else 0
        velocity = views / max(video["days_since_publish"], 1)
        hook = _hook_profile(video["title"])
        items.append(
            {
                **video,
                "published_at": published.isoformat(),
                "published_kst": published,
                "days_since_publish": video["days_since_publish"],
                "velocity_per_day": velocity,
                "engagement_rate": round(engagement, 2),
                "hook_type": hook["label"],
                "hook_key": hook["key"],
                "topic": _topic_of(video["title"]),
                "thumbnail_url": None,
                "url": None,
                "is_sample": True,
            }
        )
    avg_velocity = sum(i["velocity_per_day"] for i in items) / len(items)
    for item in items:
        item["why_high_views"] = _reasons(item, avg_velocity)
        item["score"] = round(item["velocity_per_day"] / avg_velocity, 2)
    items.sort(key=lambda i: i["velocity_per_day"], reverse=True)
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
        item["views_label"] = _format_count(item["views"])
    return {
        "source": "demo",
        "is_sample": True,
        "generated_at": datetime.now(KST).isoformat(),
        "region_code": params.get("region_code", "KR"),
        "query": params.get("query"),
        "items": items,
        "insights": SAMPLE_INSIGHTS,
        "recommended_angles": _angles(items),
        "summary": "최근 3주간 고조회수 쇼츠를 표본으로 삼은 샘플 분석입니다. "
        "실제 순위는 서버에 YOUTUBE_API_KEY를 설정하면 자동으로 대체됩니다.",
        "warnings": [warning],
    }


# ----------------------------------------------------------------------
# YouTube Data API
# ----------------------------------------------------------------------
async def _youtube_get(client: httpx.AsyncClient, path: str, params: Dict[str, Any], key: str):
    query = {**params, "key": key}
    response = await client.get(f"{YOUTUBE_API}/{path}", params=query)
    if response.status_code != 200:
        detail = ""
        try:
            detail = response.json().get("error", {}).get("message", "")
        except Exception:  # noqa: BLE001
            detail = response.text[:160]
        raise RuntimeError(f"YouTube API {response.status_code}: {detail}")
    return response.json()


async def _fetch_youtube(params: Dict[str, Any], settings: Settings) -> List[Dict[str, Any]]:
    key = settings.youtube_api_key
    max_results = int(params.get("max_results") or 6)
    region = params.get("region_code", "KR")
    query_text = (params.get("query") or "").strip()
    category = (params.get("category") or "").strip()

    async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
        if query_text:
            published_after = (datetime.now(timezone.utc) - timedelta(days=60)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            search = await _youtube_get(
                client,
                "search",
                {
                    "part": "snippet",
                    "type": "video",
                    "videoDuration": "short",
                    "order": "viewCount",
                    "maxResults": min(25, max_results * 3),
                    "regionCode": region,
                    "q": query_text,
                    "publishedAfter": published_after,
                },
                key,
            )
            ids = [item["id"]["videoId"] for item in search.get("items", []) if item.get("id")]
            if not ids:
                return []
            videos = await _youtube_get(
                client,
                "videos",
                {
                    "part": "snippet,contentDetails,statistics",
                    "id": ",".join(ids[:25]),
                    "maxResults": 25,
                },
                key,
            )
        else:
            popular_params: Dict[str, Any] = {
                "part": "snippet,contentDetails,statistics",
                "chart": "mostPopular",
                "regionCode": region,
                "maxResults": 50,
            }
            if category.isdigit():
                popular_params["videoCategoryId"] = category
            videos = await _youtube_get(client, "videos", popular_params, key)
    return videos.get("items", [])


def _build_item(raw: Dict[str, Any], now: datetime) -> Optional[Dict[str, Any]]:
    snippet = raw.get("snippet") or {}
    stats = raw.get("statistics") or {}
    details = raw.get("contentDetails") or {}
    duration = _iso_seconds(details.get("duration", ""))
    if duration <= 0 or duration > SHORTS_MAX_SECONDS:
        return None
    published = _parse_time(snippet.get("publishedAt", ""))
    if not published:
        return None
    days = max((now - published).days, 1)
    views = int(stats.get("viewCount", 0) or 0)
    likes = int(stats.get("likeCount", 0) or 0)
    comments = int(stats.get("commentCount", 0) or 0)
    if views <= 0:
        return None
    title = snippet.get("title", "")
    hook = _hook_profile(title)
    engagement = (likes + comments) / views * 100
    published_kst = published.astimezone(KST)
    thumb = (snippet.get("thumbnails") or {}).get("high") or {}
    return {
        "video_id": raw.get("id"),
        "title": title,
        "channel": snippet.get("channelTitle", ""),
        "views": views,
        "likes": likes,
        "comments": comments,
        "published_at": published.isoformat(),
        "published_kst": published_kst,
        "days_since_publish": days,
        "duration_sec": duration,
        "velocity_per_day": views / days,
        "engagement_rate": round(engagement, 2),
        "hook_type": hook["label"],
        "hook_key": hook["key"],
        "topic": _topic_of(title),
        "thumbnail_url": thumb.get("url"),
        "url": f"https://www.youtube.com/shorts/{raw.get('id')}",
        "is_sample": False,
    }


async def _enrich_with_llm(analysis: Dict[str, Any], settings: Settings) -> Dict[str, Any]:
    """Ask the LLM to sharpen the reasons; keep heuristics on any failure."""
    items = analysis["items"][:5]
    payload = [
        {
            "video_id": i["video_id"],
            "title": i["title"],
            "duration_sec": i["duration_sec"],
            "views": i["views"],
            "likes": i["likes"],
            "comments": i["comments"],
            "days": i["days_since_publish"],
            "hook": i["hook_type"],
            "topic": i["topic"],
        }
        for i in items
    ]
    system = (
        "You analyse why short-form vertical videos got high views. "
        "Answer in Korean, concise and specific. Output JSON only."
    )
    user = (
        "다음 쇼츠들의 지표를 보고 '왜 조회수가 높았는지'를 분석하세요.\n"
        f"{payload}\n\n"
        "JSON 형식:\n"
        '{"items":[{"video_id":"...","why":["이유1","이유2","이유3"],"hook_type":"훅 유형"}],'
        '"insights":[{"title":"제목","detail":"설명"}],'
        '"angles":[{"topic":"제작 추천 주제","hook":"첫 문장 예시","reason":"근거"}]}'
    )
    data = await llm.complete_json(system, user, settings, max_tokens=1400)
    if not data:
        return analysis
    by_id = {i["video_id"]: i for i in analysis["items"]}
    for patch in data.get("items") or []:
        target = by_id.get(patch.get("video_id"))
        if not target:
            continue
        why = [str(x).strip() for x in (patch.get("why") or []) if str(x).strip()]
        if why:
            target["why_high_views"] = why[:4]
        if patch.get("hook_type"):
            target["hook_type"] = str(patch["hook_type"])[:24]
    insights = []
    for item in data.get("insights") or []:
        title = str(item.get("title", "")).strip()
        detail = str(item.get("detail", "")).strip()
        if title and detail:
            insights.append({"title": title[:40], "detail": detail[:220]})
    if insights:
        analysis["insights"] = insights[:4]
    angles = []
    for item in data.get("angles") or []:
        topic = str(item.get("topic", "")).strip()
        if topic:
            angles.append(
                {
                    "topic": topic[:80],
                    "hook": str(item.get("hook", ""))[:120],
                    "reason": str(item.get("reason", ""))[:160],
                }
            )
    if angles:
        analysis["recommended_angles"] = angles[:3]
    analysis["llm_used"] = True
    return analysis


async def analyze_trends(
    params: Dict[str, Any], settings: Optional[Settings] = None
) -> Dict[str, Any]:
    cfg = settings or default_settings
    warnings: List[str] = []
    if not cfg.youtube_api_key:
        return _sample_analysis(
            params,
            "서버에 YOUTUBE_API_KEY가 없어 샘플 데이터로 분석했습니다. 키를 설정하면 실제 인기 쇼츠로 바뀝니다.",
        )

    now = datetime.now(timezone.utc)
    try:
        raw_items = await _fetch_youtube(params, cfg)
    except Exception as exc:  # noqa: BLE001 - never fail the request
        return _sample_analysis(params, f"YouTube 조회 실패({exc})로 샘플 데이터를 사용했습니다.")

    items = [item for item in (_build_item(raw, now) for raw in raw_items) if item]
    if not items:
        return _sample_analysis(params, "조건에 맞는 쇼츠를 찾지 못해 샘플 데이터를 사용했습니다.")

    avg_velocity = sum(i["velocity_per_day"] for i in items) / len(items)
    for item in items:
        item["why_high_views"] = _reasons(item, avg_velocity)
        item["score"] = round(item["velocity_per_day"] / avg_velocity, 2)
    items.sort(key=lambda i: i["velocity_per_day"], reverse=True)
    items = items[: int(params.get("max_results") or 6)]
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
        item["views_label"] = _format_count(item["views"])

    analysis: Dict[str, Any] = {
        "source": "youtube",
        "is_sample": False,
        "generated_at": datetime.now(KST).isoformat(),
        "region_code": params.get("region_code", "KR"),
        "query": params.get("query"),
        "items": items,
        "insights": _insights(items),
        "recommended_angles": _angles(items),
        "summary": f"최근 60일 내 게시된 쇼츠 {len(items)}개를 조회 속도와 참여율로 정렬했습니다.",
        "warnings": warnings,
        "llm_used": False,
    }

    if params.get("use_llm", True) and (cfg.openai_api_key or cfg.gemini_api_key):
        try:
            analysis = await _enrich_with_llm(analysis, cfg)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"LLM 분석은 건너뛰었습니다({type(exc).__name__}).")
    return _jsonable(analysis)


def _jsonable(analysis: Dict[str, Any]) -> Dict[str, Any]:
    for item in analysis.get("items", []):
        published = item.get("published_kst")
        if isinstance(published, datetime):
            item["published_kst"] = published.isoformat()
    return analysis
