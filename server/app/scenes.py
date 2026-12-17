"""Scene planner: turns a script into timed scenes with stock B-roll keywords.

v0.4 renders one visual clip per narration line (the hook, every body line and
the call-to-action), so this module is the bridge between words and footage:

* splits the narration into timed scenes using the real TTS timings,
* extracts visual keywords per scene (topic theme + a 5-language concept
  lexicon, optionally sharpened by the LLM),
* gives every scene an English stock query (Pexels/Pixabay index English) and
  a local-language query (Openverse and Wikimedia accept it),
* assigns a Ken Burns motion so a still photo never looks static.

Everything here is pure and synchronous so it can be unit tested without a
network or ffmpeg.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence

# Motions used for still images (video clips keep their own motion).
MOTIONS: Sequence[str] = (
    "zoom_in",
    "pan_right",
    "zoom_out",
    "pan_left",
    "pan_up",
    "diagonal",
)
MOTION_LABELS = {
    "zoom_in": "줌인",
    "zoom_out": "줌아웃",
    "pan_right": "우측 팬",
    "pan_left": "좌측 팬",
    "pan_up": "상향 팬",
    "diagonal": "대각 팬",
    "video": "영상 클립",
}

# English stock-photo phrases per content topic. Rotated across scenes so a
# five-scene video never repeats the same background.
TOPIC_VISUALS: Dict[str, List[str]] = {
    "facts": [
        "world map globe",
        "magnifying glass research",
        "old books library",
        "atlas paper",
        "question mark neon",
        "document archive",
    ],
    "daily": [
        "morning routine coffee",
        "kitchen home cooking",
        "hands holding smartphone",
        "desk workspace home",
        "laundry basket home",
        "city commute walking",
    ],
    "science": [
        "laboratory microscope",
        "space nebula stars",
        "dna helix science",
        "circuit board macro",
        "chemistry beaker",
        "telescope night sky",
    ],
    "history": [
        "ancient ruins stone",
        "old map paper",
        "museum artifact",
        "candle library",
        "castle stone wall",
        "archive documents",
    ],
    "animals": [
        "wild animal close up",
        "forest wildlife",
        "ocean underwater",
        "bird flying sky",
        "savanna elephant",
        "insect macro green",
    ],
    "money": [
        "coins stack macro",
        "banknote wallet",
        "calculator finance",
        "piggy bank savings",
        "stock chart screen",
        "budget notebook",
    ],
    "health": [
        "running outdoors morning",
        "healthy food bowl",
        "yoga stretching",
        "glass of water",
        "sleep bedroom night",
        "doctor stethoscope",
    ],
    "auto": [
        "city timelapse night",
        "person scrolling phone",
        "studio light abstract",
        "social media phone",
        "color gradient abstract",
        "camera film production",
    ],
}

# Concept -> localized surface forms -> English stock phrase.
# Matching is substring based, which suits Korean/Japanese/Thai (no spaces) and
# still works for English/Spanish word forms.
LEXICON: Dict[str, Dict[str, Any]] = {
    "fact": {"en": "old document archive", "ko": ["사실", "상식"], "th": ["ความจริง"], "ja": ["事実"], "es": ["dato", "hecho"]},
    "reason": {"en": "thinking person portrait", "ko": ["이유", "왜"], "th": ["เหตุผล", "ทำไม"], "ja": ["理由", "なぜ"], "es": ["razón", "por qué"]},
    "number": {"en": "numbers data screen", "ko": ["숫자", "수치", "퍼센트"], "th": ["ตัวเลข"], "ja": ["数字"], "es": ["número", "cifra"]},
    "condition": {"en": "checklist hands pen", "ko": ["조건"], "th": ["เงื่อนไข"], "ja": ["条件"], "es": ["condición"]},
    "rule": {"en": "open rule book", "ko": ["규칙", "법칙"], "th": ["กฎ"], "ja": ["ルール", "法則"], "es": ["regla"]},
    "expert": {"en": "scientist portrait lab", "ko": ["전문가", "과학자", "연구"], "th": ["ผู้เชี่ยวชาญ"], "ja": ["専門家"], "es": ["experto"]},
    "record": {"en": "old archive files", "ko": ["기록", "문서"], "th": ["บันทึก"], "ja": ["記録"], "es": ["registro"]},
    "story": {"en": "open book pages", "ko": ["이야기", "사연"], "th": ["เรื่อง"], "ja": ["話"], "es": ["historia"]},
    "people": {"en": "crowd walking street", "ko": ["사람"], "th": ["คน"], "ja": ["人"], "es": ["gente", "persona"]},
    "laugh": {"en": "laughing friends", "ko": ["웃"], "th": ["หัวเราะ"], "ja": ["笑"], "es": ["reír", "risa"]},
    "check": {"en": "magnifying glass inspection", "ko": ["확인", "검토", "점검"], "th": ["ตรวจสอบ"], "ja": ["確認"], "es": ["comprobar", "revisar"]},
    "conclusion": {"en": "meeting decision handshake", "ko": ["결론", "정리"], "th": ["ข้อสรุป"], "ja": ["結論"], "es": ["conclusión"]},
    "save": {"en": "hand holding smartphone save", "ko": ["저장", "북마크"], "th": ["บันทึกไว้"], "ja": ["保存"], "es": ["guardar"]},
    "follow": {"en": "social media follow", "ko": ["팔로우", "구독"], "th": ["ติดตาม"], "ja": ["フォロー", "登録"], "es": ["seguir", "suscrí"]},
    "money": {"en": "coins banknotes wallet", "ko": ["돈", "월급", "금전"], "th": ["เงิน"], "ja": ["お金"], "es": ["dinero"]},
    "saving": {"en": "piggy bank savings", "ko": ["저축", "모으"], "th": ["ออม"], "ja": ["貯金", "節約"], "es": ["ahorro", "ahorrar"]},
    "water": {"en": "pouring water glass", "ko": ["물"], "th": ["น้ำ"], "ja": ["水"], "es": ["agua"]},
    "sleep": {"en": "bedroom night sleep", "ko": ["수면", "잠"], "th": ["นอน"], "ja": ["睡眠", "眠"], "es": ["dormir", "sueño"]},
    "health": {"en": "healthy food vegetables", "ko": ["건강"], "th": ["สุขภาพ"], "ja": ["健康"], "es": ["salud"]},
    "exercise": {"en": "running morning park", "ko": ["운동", "걷"], "th": ["ออกกำลังกาย"], "ja": ["運動"], "es": ["ejercicio", "correr"]},
    "food": {"en": "cooking kitchen food", "ko": ["음식", "식사", "밥"], "th": ["อาหาร"], "ja": ["食べ"], "es": ["comida"]},
    "phone": {"en": "hands typing smartphone", "ko": ["스마트폰", "휴대폰", "앱"], "th": ["มือถือ"], "ja": ["スマホ", "アプリ"], "es": ["móvil", "teléfono"]},
    "battery": {"en": "phone battery charging", "ko": ["배터리", "충전"], "th": ["แบตเตอรี่"], "ja": ["バッテリー", "充電"], "es": ["batería"]},
    "work": {"en": "office desk laptop", "ko": ["일", "직장", "회사"], "th": ["งาน"], "ja": ["仕事"], "es": ["trabajo"]},
    "time": {"en": "clock ticking macro", "ko": ["시간"], "th": ["เวลา"], "ja": ["時間"], "es": ["tiempo"]},
    "history": {"en": "ancient ruins stone", "ko": ["역사", "전쟁", "고대"], "th": ["ประวัติศาสตร์", "สงคราม"], "ja": ["歴史", "戦争"], "es": ["historia", "guerra"]},
    "map": {"en": "old world map", "ko": ["지도", "세계"], "th": ["แผนที่", "โลก"], "ja": ["地図", "世界"], "es": ["mapa", "mundo"]},
    "space": {"en": "space stars galaxy", "ko": ["우주", "별", "달"], "th": ["อวกาศ", "ดาว"], "ja": ["宇宙", "星"], "es": ["espacio", "estrella"]},
    "animal": {"en": "wild animal close up", "ko": ["동물", "고양이", "강아지"], "th": ["สัตว์"], "ja": ["動物"], "es": ["animal"]},
    "ocean": {"en": "underwater ocean", "ko": ["바다", "해양", "수중"], "th": ["ทะเล", "มหาสมุทร"], "ja": ["海", "水中"], "es": ["mar", "océano"]},
    "nature": {"en": "forest sunlight trees", "ko": ["자연", "숲", "나무"], "th": ["ธรรมชาติ", "ป่า"], "ja": ["自然", "森"], "es": ["naturaleza", "bosque"]},
    "octopus": {"en": "octopus tentacles", "ko": ["문어"], "th": ["ปลาหมึก"], "ja": ["タコ"], "es": ["pulpo"]},
    "heart": {"en": "human heart anatomy", "ko": ["심장"], "th": ["หัวใจ"], "ja": ["心臓"], "es": ["corazón"]},
    "brain": {"en": "brain neurons", "ko": ["뇌", "머리"], "th": ["สมอง"], "ja": ["脳"], "es": ["cerebro"]},
    "idea": {"en": "light bulb idea", "ko": ["아이디어", "빛"], "th": ["ไอเดีย", "แสง"], "ja": ["アイデア", "光"], "es": ["idea", "luz"]},
    "growth": {"en": "plant growing time lapse", "ko": ["성장", "늘어"], "th": ["เติบโต"], "ja": ["成長"], "es": ["crecer"]},
    "compare": {"en": "scales balance comparison", "ko": ["비교", "차이"], "th": ["เปรียบเทียบ"], "ja": ["比較"], "es": ["comparar"]},
    "start": {"en": "sunrise city skyline", "ko": ["처음", "시작"], "th": ["เริ่ม"], "ja": ["最初", "始ま"], "es": ["empezar", "principio"]},
    "end": {"en": "sunset horizon silhouette", "ko": ["마지막", "끝"], "th": ["สุดท้าย", "จบ"], "ja": ["最後", "終"], "es": ["final", "último"]},
    "change": {"en": "transformation before after", "ko": ["바뀌", "달라"], "th": ["เปลี่ยน"], "ja": ["変わ"], "es": ["cambiar"]},
    "doubt": {"en": "confused person thinking", "ko": ["믿", "의심"], "th": ["เชื่อ"], "ja": ["信じ"], "es": ["creer", "duda"]},
    "science": {"en": "laboratory experiment", "ko": ["과학", "실험"], "th": ["วิทยาศาสตร์"], "ja": ["科学", "実験"], "es": ["ciencia", "experimento"]},
    "tech": {"en": "technology circuit neon", "ko": ["기술", "테크"], "th": ["เทคโนโลยี"], "ja": ["テクノロジー"], "es": ["tecnología"]},
    "habit": {"en": "morning routine coffee", "ko": ["습관", "아침"], "th": ["นิสัย", "เช้า"], "ja": ["習慣", "朝"], "es": ["hábito", "mañana"]},
    "success": {"en": "success celebration hands", "ko": ["성공", "잘"], "th": ["สำเร็จ"], "ja": ["成功"], "es": ["éxito"]},
    "subscribe": {"en": "thumbs up like", "ko": ["좋아요", "구독"], "th": ["กดไลก์"], "ja": ["高評価"], "es": ["me gusta"]},
}

# Scene-role openers/closers that read well as B-roll.
HOOK_TAGS = ["close up detail", "dramatic light"]
CTA_TAGS = ["hand holding phone", "smiling person portrait", "notebook pen writing"]

STOPWORDS = {
    "ko": {"그리고", "하지만", "그래서", "우리", "이것", "저것", "때문", "정말", "그냥", "다시"},
    "en": {
        "the", "and", "that", "this", "with", "from", "into", "your", "you", "for", "are", "was",
        "were", "have", "has", "not", "but", "they", "them", "there", "here", "what", "when",
        "why", "how", "about", "than", "then", "just", "every", "most", "more", "much", "some",
        "like", "one", "two", "three", "its", "it's", "our", "out", "can", "will", "does",
    },
    "es": {
        "que", "los", "las", "por", "para", "con", "una", "uno", "del", "como", "pero", "más",
        "esto", "esta", "este", "son", "sus", "hay", "muy", "todo", "cada", "cuando", "porque",
        "sobre", "entre", "desde", "hasta", "sin", "nos", "les", "esa", "ese",
    },
    "th": {"และ", "ที่", "คือ", "แต่", "ให้", "การ", "ความ", "ของ", "ใน", "จะ", "ได้", "ไม่"},
    "ja": {"これ", "それ", "ため", "から", "まで", "よう", "こと", "もの", "です", "ます"},
}

_LATIN = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúÑñÜü]+")
_CJK = re.compile(r"[\u3040-\u30FF\u4E00-\u9FFF]+")
_THAI = re.compile(r"[\u0E00-\u0E7F]+")
_KOREAN = re.compile(r"[가-힣]+")


def _norm(text: str) -> str:
    return (text or "").lower()


def _forms(forms: Dict[str, Any], language: str) -> List[str]:
    """Surface forms for a language; English uses the words of the stock phrase."""
    if language == "en":
        phrase = str(forms.get("en") or "")
        return [word for word in phrase.split() if len(word) >= 3 and word not in STOPWORDS["en"]]
    keys = forms.get(language)
    if isinstance(keys, str):
        return [keys]
    return list(keys or [])


def _concept_hits(text: str, language: str) -> List[str]:
    """Return concept ids mentioned in ``text`` ordered by first appearance."""
    lowered = _norm(text)
    hits: List[tuple] = []
    for concept, forms in LEXICON.items():
        keys = _forms(forms, language)
        best = -1
        for key in keys:
            position = lowered.find(_norm(key))
            if position >= 0 and (best < 0 or position < best):
                best = position
        if best >= 0:
            hits.append((best, concept))
    hits.sort(key=lambda item: item[0])
    return [concept for _, concept in hits]


def _local_tokens(text: str, language: str) -> List[str]:
    """Readable keywords in the script's own language (for keyless providers)."""
    stops = STOPWORDS.get(language, set())
    tokens: List[str] = []
    for match in _LATIN.findall(text or ""):
        word = match.strip().lower()
        if len(word) >= 3 and word not in stops:
            tokens.append(word)
    for match in _KOREAN.findall(text or ""):
        if len(match) >= 2 and match not in stops:
            tokens.append(match)
    for pattern in (_CJK, _THAI):
        for match in pattern.findall(text or ""):
            if len(match) >= 2:
                tokens.append(match[:12])
    seen: List[str] = []
    for token in tokens:
        if token not in seen:
            seen.append(token)
    return seen[:4]


def _dedupe(items: Iterable[str], limit: int = 4) -> List[str]:
    out: List[str] = []
    for item in items:
        cleaned = re.sub(r"\s+", " ", str(item or "")).strip()
        if cleaned and cleaned.lower() not in {value.lower() for value in out}:
            out.append(cleaned)
        if len(out) >= limit:
            break
    return out


def _theme(topic: Optional[str]) -> List[str]:
    key = (topic or "auto").strip().lower()
    return TOPIC_VISUALS.get(key) or TOPIC_VISUALS["auto"]


def _keywords_for(
    text: str,
    role: str,
    topic: Optional[str],
    language: str,
    order: int,
    extra: Optional[Sequence[str]] = None,
) -> List[str]:
    theme = _theme(topic)
    concepts = _concept_hits(text, language)
    tags: List[str] = []

    if role == "hook":
        tags.extend(theme[0:2])
        tags.extend(LEXICON[c]["en"] for c in concepts[:2])
        tags.extend(HOOK_TAGS[:1])
    elif role == "cta":
        tags.extend(CTA_TAGS[order % len(CTA_TAGS):order % len(CTA_TAGS) + 1])
        tags.extend(theme[order % len(theme):order % len(theme) + 1])
        tags.extend(LEXICON[c]["en"] for c in concepts[:1])
    else:
        tags.extend(LEXICON[c]["en"] for c in concepts[:3])
        if len(tags) < 2:
            tags.append(theme[order % len(theme)])
        tags.append(theme[(order + 2) % len(theme)])

    if extra:
        tags = [str(item) for item in extra if str(item).strip()] + tags
    return _dedupe(tags, 4)


def _query_from(tags: Sequence[str], max_words: int = 4) -> str:
    words: List[str] = []
    for tag in tags:
        for word in str(tag).split():
            if word and word.lower() not in {w.lower() for w in words}:
                words.append(word)
            if len(words) >= max_words:
                return " ".join(words)
    return " ".join(words)


def _local_query(text: str, language: str, concepts: Sequence[str]) -> str:
    parts: List[str] = []
    for concept in concepts[:2]:
        forms = LEXICON[concept]
        if language == "en":
            parts.append(str(forms.get("en") or ""))
            continue
        surface = _forms(forms, language)
        if surface:
            parts.append(surface[0])
    parts.extend(_local_tokens(text, language))
    return " ".join(dict.fromkeys(parts))[:60]


def _boundaries(timings: Sequence[Sequence[Any]], total: float) -> List[float]:
    """Cut points that land inside the small silence between narration lines."""
    bounds: List[float] = [0.0]
    for index in range(1, len(timings)):
        prev_end = float(timings[index - 1][1])
        next_start = float(timings[index][0])
        cut = (prev_end + next_start) / 2 if next_start > prev_end else next_start
        cut = max(cut, bounds[-1] + 0.6)
        bounds.append(cut)
    bounds.append(max(float(total), bounds[-1] + 0.8))
    return bounds


def plan_scenes(
    script: Dict[str, Any],
    timings: Sequence[Sequence[Any]],
    language: str,
    topic: Optional[str] = None,
    keyword: Optional[str] = None,
    total_seconds: Optional[float] = None,
    max_scene_seconds: float = 6.5,
    llm_keywords: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """Build the timed scene list for one language.

    ``timings`` is the ``(start, end, text)`` list produced by ``tts``. When it
    is empty the script is estimated so demo runs still get a plan.
    """
    lines = [str(line) for line in (script.get("narration") or []) if str(line).strip()]
    if not lines:
        return []

    if timings and len(timings) == len(lines):
        total = float(total_seconds or timings[-1][1])
        bounds = _boundaries(timings, total)
    else:
        # Estimate: ~5.6 Korean characters per second, matched to the target.
        cps = 5.6 if language in {"ko", "ja"} else 11.0 if language == "th" else 13.5
        spans = [max(1.8, len(line) / cps) for line in lines]
        total = float(total_seconds or (sum(spans) + 0.3 * len(spans)))
        scale = total / max(sum(spans) + 0.3 * len(spans), 0.1)
        bounds = [0.0]
        for span in spans:
            bounds.append(bounds[-1] + (span + 0.3) * scale)
        total = bounds[-1]

    scenes: List[Dict[str, Any]] = []
    for index, line in enumerate(lines):
        role = "hook" if index == 0 else ("cta" if index == len(lines) - 1 else "body")
        start, end = bounds[index], bounds[index + 1]
        if end - start < 1.2:  # keep the shortest possible readable shot
            end = start + 1.2
        tags = _keywords_for(
            line,
            role,
            topic,
            language,
            index,
            extra=llm_keywords if role == "body" else None,
        )
        scenes.append(
            {
                "index": len(scenes),
                "role": role,
                "text": line,
                "start": round(start, 2),
                "end": round(end, 2),
                "keywords": tags,
                "query": _query_from(tags),
                "fallback_query": _theme(topic)[index % len(_theme(topic))],
                "query_local": _local_query(line, language, _concept_hits(line, language)),
                "motion": MOTIONS[len(scenes) % len(MOTIONS)],
            }
        )

    # Long lines get a second shot so there is a cut at least every ~6.5s.
    expanded: List[Dict[str, Any]] = []
    for scene in scenes:
        span = scene["end"] - scene["start"]
        parts = max(1, int(math.ceil(span / max_scene_seconds)))
        if parts == 1:
            expanded.append(scene)
            continue
        piece = span / parts
        for part in range(parts):
            clone = dict(scene)
            clone["index"] = len(expanded)
            clone["start"] = round(scene["start"] + piece * part, 2)
            clone["end"] = round(scene["start"] + piece * (part + 1), 2)
            clone["part"] = part
            clone["parts"] = parts
            if part:
                theme = _theme(topic)
                extra_tag = theme[(len(expanded) + 1) % len(theme)]
                tags = list(scene["keywords"])
                if extra_tag not in tags:
                    tags = (tags[:-1] + [extra_tag]) if len(tags) >= 3 else tags + [extra_tag]
                clone["keywords"] = _dedupe(tags, 4)
                clone["query"] = _query_from(clone["keywords"])
            clone["motion"] = MOTIONS[len(expanded) % len(MOTIONS)]
            expanded.append(clone)

    # Cuts must tile [0, total] without overlap, and indices must be unique.
    for prev, current in zip(expanded, expanded[1:]):
        current["start"] = prev["end"]
    for position, scene in enumerate(expanded):
        scene["index"] = position
    if expanded:
        expanded[0]["start"] = 0.0
        expanded[-1]["end"] = round(max(total, expanded[-1]["start"] + 1.0), 2)

    for scene in expanded:
        scene["duration"] = round(max(scene["end"] - scene["start"], 0.4), 2)
        scene["motion_label"] = MOTION_LABELS.get(scene["motion"], scene["motion"])
    return expanded


def scene_summary(scenes: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for scene in scenes:
        provider = (scene.get("media") or {}).get("provider") or "pending"
        counts[provider] = counts.get(provider, 0) + 1
    return counts


async def llm_visual_keywords(
    script: Dict[str, Any],
    language: str,
    topic: Optional[str],
    cfg,
) -> List[str]:
    """Ask the LLM for extra English B-roll tags. Returns [] without a key."""
    from . import llm  # local import keeps this module import-light for tests

    if not (getattr(cfg, "openai_api_key", "") or getattr(cfg, "gemini_api_key", "")):
        return []
    lines = script.get("narration") or []
    if not lines:
        return []
    system = (
        "You pick stock footage keywords for vertical short videos. "
        "Answer only with JSON: {\"keywords\": [\"...\"]}."
    )
    user = (
        f"Topic: {topic or 'general'}\n"
        f"Script language: {language}\n"
        "Script lines:\n"
        + "\n".join(f"{i+1}. {line}" for i, line in enumerate(lines))
        + "\n\nGive 6 short English stock-footage search tags (1-2 words each) that "
        "visually match these lines: concrete objects, places or actions only. No brands."
    )
    data = await llm.complete_json(system, user, cfg, max_tokens=400)
    if not data:
        return []
    raw = data.get("keywords") or []
    return _dedupe([str(item) for item in raw], 6)
