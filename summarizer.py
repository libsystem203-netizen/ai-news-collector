import json
import os
import re

import anthropic

MODEL = os.environ.get("NEWS_MODEL", "claude-haiku-5-5")

_client: anthropic.Anthropic | None = None


def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _system_prompt(categories: list[tuple[str, str]]) -> str:
    listing = "\n".join(f"- {n}: {d}" if d else f"- {n}" for n, d in categories)
    return (
        "당신은 AI 뉴스 편집자입니다. 영문 기사의 제목과 본문을 받아 한국어로 번역·요약하고 분류합니다. "
        "반드시 JSON 객체 하나만 출력하세요: "
        '{"title_ko": "자연스러운 한국어 제목", "summary_ko": "핵심을 담은 2~3문장 요약", '
        '"category": "카테고리 이름"}. '
        "category는 아래 목록의 이름 중 정확히 하나여야 하며, 어디에도 맞지 않으면 빈 문자열(\"\")로 두세요.\n"
        f"{listing}\n"
        "기사에 없는 내용은 추가하지 말고, 고유명사(제품/회사명)는 원문 표기를 유지하세요."
    )


def classify(title: str, summary: str, categories: list[tuple[str, str]]) -> str | None:
    """Pick one category for an already-translated article. Returns None if none fits."""
    listing = "\n".join(f"- {n}: {d}" if d else f"- {n}" for n, d in categories)
    resp = _get_client().messages.create(
        model=MODEL,
        max_tokens=200,
        system=(
            "AI 뉴스 기사를 아래 카테고리 중 하나로 분류하세요. 카테고리 이름만 정확히 출력하고, "
            "어디에도 맞지 않으면 빈 문자열만 출력하세요.\n" + listing
        ),
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"제목: {title}\n요약: {summary}"}],
    )
    answer = "".join(b.text for b in resp.content if b.type == "text").strip().strip('"\'')
    return answer if answer in {n for n, _ in categories} else None


def summarize(title: str, content: str, categories: list[tuple[str, str]]) -> dict:
    """Translate, summarize and categorize one article. Raises on failure.

    `categories` is a list of (name, description). The returned category is None
    when the model answered with something outside that list.
    """
    resp = _get_client().messages.create(
        model=MODEL,
        max_tokens=2000,
        system=_system_prompt(categories),
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"제목: {title}\n\n본문:\n{content or '(본문 없음)'}"}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON in response (stop_reason={resp.stop_reason})")
    data = json.loads(m.group(0))
    category = str(data.get("category", "")).strip()
    return {
        "title_ko": data["title_ko"].strip(),
        "summary_ko": data["summary_ko"].strip(),
        "category": category if category in {n for n, _ in categories} else None,
    }
