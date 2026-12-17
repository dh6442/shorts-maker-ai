"""Script writing: LLM first, hand-written multilingual templates as fallback.

Templates exist so demo mode (no API key, no network) still produces usable
scripts in all five languages instead of machine-translated Korean.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from . import llm
from .config import Settings, settings as default_settings
from .languages import LANGUAGES, language_label, style_label

# Preset topics, localised. Values are noun phrases that fit every frame below.
TOPICS: Dict[str, Dict[str, str]] = {
    "auto": {
        "ko": "요즘 가장 많이 보는 쇼츠",
        "th": "คลิปสั้นที่คนดูมากที่สุดตอนนี้",
        "ja": "いま最も見られているショート",
        "en": "the short videos everyone is watching right now",
        "es": "los videos cortos más vistos de ahora",
    },
    "facts": {
        "ko": "세계의 신기한 사실",
        "th": "เรื่องจริงสุดแปลกจากทั่วโลก",
        "ja": "世界の不思議な事実",
        "en": "weird facts from around the world",
        "es": "datos curiosos del mundo",
    },
    "daily": {
        "ko": "일상 속 생활 정보",
        "th": "เรื่องน่ารู้ในชีวิตประจำวัน",
        "ja": "暮らしの生活情報",
        "en": "everyday life hacks",
        "es": "trucos para la vida diaria",
    },
    "science": {
        "ko": "과학·기술 이야기",
        "th": "เรื่องวิทยาศาสตร์และเทคโนโลยี",
        "ja": "科学とテクノロジーの話",
        "en": "science and technology",
        "es": "ciencia y tecnología",
    },
    "history": {
        "ko": "역사·미스터리",
        "th": "ประวัติศาสตร์และเรื่องลึกลับ",
        "ja": "歴史とミステリー",
        "en": "history and mysteries",
        "es": "historia y misterios",
    },
    "animals": {
        "ko": "동물·자연",
        "th": "สัตว์และธรรมชาติ",
        "ja": "動物と自然",
        "en": "animals and nature",
        "es": "animales y naturaleza",
    },
    "money": {
        "ko": "돈·경제·재테크 기초",
        "th": "เรื่องเงินและการออม",
        "ja": "お金と資産形成の基本",
        "en": "money and saving basics",
        "es": "dinero y ahorro básico",
    },
    "health": {
        "ko": "건강·생활습관",
        "th": "สุขภาพและนิสัยการใช้ชีวิต",
        "ja": "健康と生活習慣",
        "en": "health and daily habits",
        "es": "salud y hábitos diarios",
    },
}

TEMPLATES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "ko": {
        "informative": {
            "hook": "{topic}, 정말 알고 계셨나요?",
            "body": [
                "우리가 무심코 지나치는 이 주제에는 생각보다 정교한 이유가 숨어 있습니다.",
                "핵심은 '신기하다'가 아니라 '왜 그런가'입니다. 이유를 알면 훨씬 오래 기억에 남습니다.",
                "먼저 확인할 것은 숫자와 조건입니다. 같은 사실도 조건이 바뀌면 결론이 달라집니다.",
                "전문가들이 공통으로 말하는 건 예외보다 규칙을 먼저 보라는 것입니다.",
                "그래서 결론만 외우기보다 과정을 따라가는 편이 훨씬 재미있습니다.",
            ],
            "cta": "도움이 됐다면 저장해 두고, 다음 영상에서 더 깊이 파보겠습니다.",
            "title": "{topic} — 30초로 정리",
        },
        "story": {
            "hook": "{topic}. 처음엔 아무도 믿지 않았습니다.",
            "body": [
                "처음 이 이야기가 나왔을 때, 사람들은 대부분 웃어넘겼습니다.",
                "그런데 한 사람이 직접 확인해 보겠다고 나섰고, 결과는 예상과 달랐습니다.",
                "기록이 남아 있었고, 그 기록은 우리가 알고 있던 상식과 정면으로 부딪혔습니다.",
                "이후 같은 사례가 여러 곳에서 발견되면서 이야기는 완전히 달라졌습니다.",
                "결국 중요한 건 사실 자체보다, 우리가 얼마나 쉽게 단정하는가였습니다.",
            ],
            "cta": "결말이 궁금했다면 저장하고, 다음 이야기도 들어보세요.",
            "title": "{topic}, 아무도 몰랐던 이야기",
        },
        "list": {
            "hook": "{topic}, 딱 세 가지만 기억하세요.",
            "body": [
                "첫째, 가장 중요한 조건부터 확인하세요. 조건을 놓치면 결론이 뒤집힙니다.",
                "둘째, 예외보다 규칙을 보세요. 규칙을 알면 처음 보는 상황에도 대응할 수 있습니다.",
                "셋째, 숫자로 비교하세요. 느낌보다 숫자가 훨씬 정확합니다.",
                "이 세 가지만 지켜도 같은 정보를 두 배로 활용할 수 있습니다.",
                "반대로 이 셋을 놓치면 좋은 정보도 그냥 지나가게 됩니다.",
            ],
            "cta": "저장해 두고 필요할 때 다시 보세요.",
            "title": "{topic} 3가지, 이것만 보세요",
        },
    },
    "th": {
        "informative": {
            "hook": "{topic} — เรื่องนี้หลายคนยังไม่รู้",
            "body": [
                "สิ่งที่เรามองข้ามไปในทุกวัน บางครั้งมีเหตุผลที่น่าสนใจซ่อนอยู่",
                "ประเด็นสำคัญไม่ใช่ว่ามันแปลก แต่คือทำไมมันถึงเกิดขึ้น",
                "เริ่มจากตัวเลขและเงื่อนไขก่อน เพราะถ้าเงื่อนไขเปลี่ยน คำตอบก็เปลี่ยน",
                "ผู้เชี่ยวชาญมักบอกให้ดูที่กฎก่อน ไม่ใช่ข้อยกเว้น",
                "ถ้าตามดูที่มาที่ไป จะสนุกและจำได้นานกว่าการรู้แค่คำตอบ",
            ],
            "cta": "ถ้าชอบคลิปนี้ กดบันทึกไว้ แล้วรอตอนต่อไปนะครับ",
            "title": "{topic} — สรุปใน 30 วินาที",
        },
        "story": {
            "hook": "{topic} ตอนแรกไม่มีใครเชื่อเรื่องนี้",
            "body": [
                "เมื่อเรื่องนี้ถูกเล่าครั้งแรก คนส่วนใหญ่หัวเราะและไม่สนใจ",
                "แต่มีคนหนึ่งตัดสินใจลองตรวจสอบด้วยตัวเอง และผลออกมาไม่เหมือนที่คิด",
                "มีบันทึกเหลืออยู่ และบันทึกนั้นขัดกับสิ่งที่เรารู้กันมาโดยตลอด",
                "ต่อมามีการพบกรณีคล้ายกันในหลายที่ เรื่องนี้จึงเปลี่ยนไปทั้งหมด",
                "สุดท้ายสิ่งสำคัญไม่ใช่ตัวข้อเท็จจริง แต่อยู่ที่เราเชื่ออะไรเร็วเกินไป",
            ],
            "cta": "ถ้าอยากรู้ตอนจบ กดบันทึกและติดตามไว้เลย",
            "title": "{topic} เรื่องที่ไม่มีใครรู้",
        },
        "list": {
            "hook": "{topic} จำแค่ 3 ข้อก็พอ",
            "body": [
                "ข้อแรก เช็กเงื่อนไขที่สำคัญที่สุดก่อน เพราะถ้าพลาดข้อสรุปจะกลับกัน",
                "ข้อสอง ดูที่กฎไม่ใช่ข้อยกเว้น เพราะกฎช่วยให้รับมือสถานการณ์ใหม่ได้",
                "ข้อสาม เปรียบเทียบด้วยตัวเลข ไม่ใช่ความรู้สึก",
                "แค่สามข้อนี้ก็ใช้ข้อมูลเดิมได้คุ้มขึ้นเป็นเท่าตัว",
                "แต่ถ้าละเลยทั้งสามข้อ ข้อมูลดี ๆ ก็ผ่านไปเฉย ๆ",
            ],
            "cta": "บันทึกไว้แล้วกลับมาดูใหม่เมื่อจำเป็นนะครับ",
            "title": "{topic} 3 ข้อที่ต้องรู้",
        },
    },
    "ja": {
        "informative": {
            "hook": "{topic}、実は知らない人が多いんです",
            "body": [
                "毎日なにげなく見過ごしていることにも、面白い理由が隠れています。",
                "大切なのは「珍しい」ことではなく「なぜそうなるのか」を知ることです。",
                "まず数字と条件を確認しましょう。条件が変われば答えも変わります。",
                "専門家は例外よりルールを先に見るように言います。",
                "結論より過程を追ったほうが、ずっと記憶に残ります。",
            ],
            "cta": "役に立ったら保存して、次の動画も見てください。",
            "title": "{topic} — 30秒でまとめ",
        },
        "story": {
            "hook": "{topic}。最初は誰も信じていませんでした。",
            "body": [
                "この話が初めて出たとき、ほとんどの人は笑って聞き流しました。",
                "ところが一人が自分で確かめると決めて、結果は予想と違いました。",
                "記録が残っていて、それは私たちの常識と正面からぶつかりました。",
                "その後、同じ例がいくつもの場所で見つかり、話は一変しました。",
                "結局大切なのは事実そのものより、私たちがどれほどすぐ決めつけるかです。",
            ],
            "cta": "続きが気になったら保存して、次の話も聞いてください。",
            "title": "{topic}、誰も知らなかった話",
        },
        "list": {
            "hook": "{topic}、覚えるのは3つだけです",
            "body": [
                "1つ目、いちばん大事な条件から確認しましょう。条件を外すと結論が逆になります。",
                "2つ目、例外よりルールを見てください。ルールを知れば初めての場面にも対応できます。",
                "3つ目、感覚ではなく数字で比べましょう。数字のほうがずっと正確です。",
                "この3つだけ守れば、同じ情報を2倍活用できます。",
                "逆に3つとも外すと、良い情報もただ通り過ぎてしまいます。",
            ],
            "cta": "保存して、必要なときにまた見てください。",
            "title": "{topic} 3つのポイント",
        },
    },
    "en": {
        "informative": {
            "hook": "Nobody talks about this side of {topic}.",
            "body": [
                "We scroll past it every day, but there is a surprisingly precise reason behind it.",
                "The interesting part isn't that it's strange. It's understanding why it happens.",
                "Start with the numbers and the conditions. Change the condition and the answer changes.",
                "Experts usually look at the rule first, not the exception.",
                "Follow the process instead of memorising the conclusion, and it actually sticks.",
            ],
            "cta": "Save this if it helped, and follow for the next one.",
            "title": "{topic} — explained in 30 seconds",
        },
        "story": {
            "hook": "At first, nobody believed this story about {topic}.",
            "body": [
                "When the story first came out, most people laughed and moved on.",
                "Then one person decided to check it themselves, and the result was not what anyone expected.",
                "There was a record left behind, and it directly contradicted what we thought we knew.",
                "More cases turned up in other places, and the whole story changed.",
                "In the end the point isn't the fact itself. It's how quickly we jump to conclusions.",
            ],
            "cta": "Save this if you want the ending, and follow for the next story.",
            "title": "{topic}: the story nobody knew",
        },
        "list": {
            "hook": "Only three things matter about {topic}.",
            "body": [
                "One: check the most important condition first. Miss it and the answer flips.",
                "Two: look at the rule, not the exception. Rules let you handle situations you have never seen.",
                "Three: compare with numbers, not feelings. Numbers are far more accurate.",
                "Keep these three and the same information works twice as hard for you.",
                "Skip them and even good information just slides past.",
            ],
            "cta": "Save this and come back when you need it.",
            "title": "3 things to know about {topic}",
        },
    },
    "es": {
        "informative": {
            "hook": "Nadie te cuenta este lado de {topic}.",
            "body": [
                "Lo vemos todos los días, pero detrás hay una razón sorprendentemente precisa.",
                "Lo interesante no es que sea raro, sino entender por qué ocurre.",
                "Empieza por los números y las condiciones: si cambian, la respuesta cambia.",
                "Los expertos miran primero la regla, no la excepción.",
                "Sigue el proceso en lugar de memorizar la conclusión, y se te queda.",
            ],
            "cta": "Guarda este video si te sirvió y sígueme para el siguiente.",
            "title": "{topic} — explicado en 30 segundos",
        },
        "story": {
            "hook": "Al principio nadie creía esta historia sobre {topic}.",
            "body": [
                "Cuando salió la historia, casi todos se rieron y siguieron con lo suyo.",
                "Hasta que una persona decidió comprobarlo por su cuenta, y el resultado no fue el esperado.",
                "Había un registro que contradecía todo lo que creíamos saber.",
                "Aparecieron más casos en otros lugares y la historia cambió por completo.",
                "Al final lo importante no es el dato, sino lo rápido que sacamos conclusiones.",
            ],
            "cta": "Guarda el video si quieres el final y sígueme para la próxima historia.",
            "title": "{topic}: la historia que nadie conocía",
        },
        "list": {
            "hook": "Solo tres cosas importan sobre {topic}.",
            "body": [
                "Uno: revisa primero la condición más importante. Si la fallas, la respuesta se invierte.",
                "Dos: mira la regla, no la excepción. Las reglas sirven incluso en situaciones nuevas.",
                "Tres: compara con números, no con sensaciones. Los números son mucho más exactos.",
                "Con estas tres, la misma información te rinde el doble.",
                "Sin ellas, hasta la mejor información se te escapa.",
            ],
            "cta": "Guárdalo y vuelve cuando lo necesites.",
            "title": "3 cosas sobre {topic}",
        },
    },
}


def topic_phrase(topic: str, language: str, keyword: Optional[str]) -> str:
    if keyword and keyword.strip():
        return keyword.strip()
    table = TOPICS.get(topic) or TOPICS["auto"]
    return table.get(language, table["ko"])


def _fill(text: str, topic: str) -> str:
    return text.format(topic=topic)


def estimate_seconds(lines: List[str], language: str) -> float:
    cps = LANGUAGES.get(language, LANGUAGES["ko"])["chars_per_sec"]
    chars = sum(len(line) for line in lines)
    return round(chars / cps + 0.28 * len(lines), 1)


def _title(style: str, topic: str, language: str) -> str:
    return _fill(TEMPLATES[language][style]["title"], topic)


def _hashtags(language: str, topic: str) -> List[str]:
    base = list(LANGUAGES.get(language, LANGUAGES["ko"])["hashtags"])
    tag = "#" + re.sub(r"[^\w가-힣\u0E00-\u0E7F\u3040-\u30FF\u4E00-\u9FFF]", "", topic)[:14]
    if len(tag) > 1 and tag not in base:
        base.append(tag)
    return base[:4]


def build_template_script(
    language: str,
    topic: str,
    keyword: Optional[str],
    duration: int,
    style: str,
) -> Dict[str, Any]:
    phrase = topic_phrase(topic, language, keyword)
    template = TEMPLATES[language][style]
    cps = LANGUAGES.get(language, LANGUAGES["ko"])["chars_per_sec"]
    budget = cps * max(duration - 1.5, 8)

    hook = _fill(template["hook"], phrase)
    lines: List[str] = [hook]
    used_chars = len(hook)
    for line in template["body"]:
        if used_chars + len(line) > budget * 1.08 and len(lines) >= 3:
            break
        lines.append(_fill(line, phrase))
        used_chars += len(line)
    cta = _fill(template["cta"], phrase)
    lines.append(cta)

    hashtags = _hashtags(language, phrase)
    return {
        "language": language,
        "language_name": language_label(language),
        "title": _title(style, phrase, language),
        "hook": hook,
        "body": lines[1:-1],
        "cta": cta,
        "narration": lines,
        "description": f"{lines[0]}\n\n{' '.join(hashtags)}",
        "hashtags": hashtags,
        "style": style,
        "style_label": style_label(style),
        "estimated_seconds": estimate_seconds(lines, language),
        "source": "template",
    }


def _normalize_llm_script(raw: Dict[str, Any], language: str, style: str, duration: int) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    hook = str(raw.get("hook", "")).strip()
    body = [str(x).strip() for x in (raw.get("body") or []) if str(x).strip()]
    cta = str(raw.get("cta", "")).strip()
    title = str(raw.get("title", "")).strip()
    if not hook or len(body) < 2 or not cta:
        return None
    hashtags = [str(x).strip() for x in (raw.get("hashtags") or []) if str(x).strip()]
    if not hashtags:
        hashtags = _hashtags(language, title or hook)
    narration = [hook] + body + [cta]
    return {
        "language": language,
        "language_name": language_label(language),
        "title": title or hook[:40],
        "hook": hook,
        "body": body,
        "cta": cta,
        "narration": narration,
        "description": str(raw.get("description", "")).strip()
        or f"{hook}\n\n{' '.join(hashtags)}",
        "hashtags": hashtags[:5],
        "style": style,
        "style_label": style_label(style),
        "estimated_seconds": estimate_seconds(narration, language),
        "source": "llm",
    }


def _trend_brief(trend: Optional[Dict[str, Any]]) -> str:
    if not trend:
        return "제공된 트렌드 분석 없음"
    lines = [f"- {item.get('hook_type')}: {item.get('title')} ({item.get('views_label')}회)"
             for item in (trend.get("items") or [])[:4]]
    insight = (trend.get("insights") or [{}])[0].get("detail", "")
    return "\n".join(lines) + (f"\n핵심 인사이트: {insight}" if insight else "")


async def generate_scripts(
    request: Dict[str, Any],
    trend: Optional[Dict[str, Any]],
    settings: Optional[Settings] = None,
) -> Dict[str, Dict[str, Any]]:
    """Generate one script per requested language, LLM first then templates."""
    cfg = settings or default_settings
    languages: List[str] = request["languages"]
    topic: str = request.get("topic", "auto")
    keyword: Optional[str] = request.get("keyword")
    duration: int = request["duration"]
    style: str = request.get("style", "informative")

    llm_scripts: Dict[str, Dict[str, Any]] = {}
    if cfg.openai_api_key or cfg.gemini_api_key:
        wanted = ", ".join(f"{code}({language_label(code)})" for code in languages)
        line_count = 3 if duration <= 32 else 4 if duration <= 50 else 5
        system = (
            "You are a short-form script writer for vertical videos (YouTube Shorts, TikTok, Reels). "
            "Write native, idiomatic copy in each requested language — never word-for-word translation. "
            "Every hook must earn attention within the first 3 seconds. Output JSON only."
        )
        user = (
            f"주제: {topic_phrase(topic, 'ko', keyword)}\n"
            f"영상 길이: {duration}초\n"
            f"구성 스타일: {style_label(style)}\n"
            f"나레이션 톤: {request.get('voice_tone')}\n"
            f"필요 언어: {wanted}\n"
            f"참고할 고조회수 트렌드:\n{_trend_brief(trend)}\n\n"
            "각 언어로 3초 훅 1문장, 본문 "
            f"{line_count}문장, 마무리 1문장을 쓰세요. 본문은 구체적인 사실·숫자·비교를 포함하고 "
            "같은 말을 반복하지 마세요. 제목은 40자 이내, 설명은 2줄 이내.\n"
            "JSON 형식:\n"
            '{"scripts":{"ko":{"title":"","hook":"","body":["",""],"cta":"","description":"","hashtags":["#"]}}}'
        )
        data = await llm.complete_json(system, user, cfg, max_tokens=2200)
        if data:
            raw_scripts = data.get("scripts") or {}
            for code in languages:
                normalized = _normalize_llm_script(raw_scripts.get(code), code, style, duration)
                if normalized:
                    llm_scripts[code] = normalized

    result: Dict[str, Dict[str, Any]] = {}
    for code in languages:
        result[code] = llm_scripts.get(code) or build_template_script(
            code, topic, keyword, duration, style
        )
    return result
