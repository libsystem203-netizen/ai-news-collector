import calendar
import html
import json
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import feedparser

CONFIG_PATH = Path(__file__).parent / "feeds.json"
socket.setdefaulttimeout(15)

_TAG = re.compile(r"<[^>]+>")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", text or ""))).strip()


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36 ai-news-collector/0.1"
)


def _parse_with_retry(url: str):
    """Parse a feed; retry once after a short pause when rate-limited or empty."""
    parsed = feedparser.parse(url, agent=USER_AGENT)
    if not parsed.entries and parsed.get("status") in (429, 503):
        time.sleep(3)
        parsed = feedparser.parse(url, agent=USER_AGENT)
    return parsed


def _fetch_one(feed: dict, limit: int) -> tuple[list[dict], str | None]:
    try:
        parsed = _parse_with_retry(feed["url"])
    except Exception as e:  # network/parse failure: skip this feed
        return [], f"{feed['name']}: {e}"
    if not parsed.entries:
        return [], f"{feed['name']}: no entries (status={parsed.get('status')})"
    items = []
    for e in parsed.entries[:limit]:
        link = e.get("link")
        if not link:
            continue
        ts = e.get("published_parsed") or e.get("updated_parsed")
        published = calendar.timegm(ts) if ts else int(time.time())
        body = e.get("content", [{}])[0].get("value") or e.get("summary", "")
        items.append({
            "url": link,
            "source": feed["name"],
            "title_en": _clean(e.get("title", "")),
            "content_en": _clean(body)[:6000],
            "published": published,
            "author": _clean(e.get("author", "")),
        })
    return items, None


def collect(feeds: list[dict]) -> tuple[list[dict], list[str]]:
    """Fetch the given feeds ({"name", "url"}) in parallel. Returns (articles, errors)."""
    if not feeds:
        return [], ["등록된 소스가 없습니다. '소스 관리'에서 RSS를 추가하세요."]
    limit = load_config().get("per_feed_limit", 10)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda f: _fetch_one(f, limit), feeds))
    articles, errors = [], []
    for items, err in results:
        articles.extend(items)
        if err:
            errors.append(err)
    return articles, errors
