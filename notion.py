"""Save articles to a Notion database through the Notion REST API.

Configure with env vars:
  NOTION_TOKEN        internal integration secret
  NOTION_DATABASE_ID  target database (must be shared with that integration)
"""
import json
import os
import urllib.error
import urllib.request

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"

_schema: dict | None = None  # cached {"title": prop name, "url": prop name | None}


class NotionError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def configured() -> bool:
    return bool(os.environ.get("NOTION_TOKEN") and os.environ.get("NOTION_DATABASE_ID"))


def _request(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
            "Notion-Version": VERSION,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("message", "")
        except Exception:
            msg = ""
        if e.code == 401:
            msg = "Notion 토큰이 올바르지 않습니다."
        elif e.code == 404:
            msg = "데이터베이스를 찾을 수 없습니다. ID를 확인하고, 해당 데이터베이스에 통합(Integration)을 연결했는지 확인하세요."
        raise NotionError(msg or f"Notion API 오류 ({e.code})", 502)
    except urllib.error.URLError as e:
        raise NotionError(f"Notion에 연결할 수 없습니다: {e.reason}", 502)


def _get_schema() -> dict:
    global _schema
    if _schema is None:
        db = _request("GET", f"/databases/{os.environ['NOTION_DATABASE_ID'].strip()}")
        props = db.get("properties", {})
        title = next((k for k, v in props.items() if v["type"] == "title"), None)
        if title is None:
            raise NotionError("데이터베이스에 제목(title) 속성이 없습니다.")
        _schema = {"title": title, "url": next((k for k, v in props.items() if v["type"] == "url"), None)}
    return _schema


def _text(content: str) -> list[dict]:
    return [{"type": "text", "text": {"content": content[:2000]}}]


def save_article(a: dict) -> str:
    """Create one page for the article. Returns the Notion page URL."""
    schema = _get_schema()
    props = {schema["title"]: {"title": _text(a["title"])}}
    if schema["url"]:
        props[schema["url"]] = {"url": a["url"]}

    meta = " · ".join(x for x in (a["source"], a["category"], a["date"]) if x)
    children = [
        {"object": "block", "type": "paragraph", "paragraph": {"rich_text": _text(meta)}},
        {"object": "block", "type": "paragraph", "paragraph": {"rich_text": _text(a["summary"])}},
    ]
    if a.get("title_en") and a["title_en"] != a["title"]:
        children.append({"object": "block", "type": "paragraph", "paragraph": {"rich_text": _text(a["title_en"])}})
    children.append({"object": "block", "type": "bookmark", "bookmark": {"url": a["url"]}})

    page = _request("POST", "/pages", {
        "parent": {"database_id": os.environ["NOTION_DATABASE_ID"].strip()},
        "properties": props,
        "children": children,
    })
    return page.get("url", "")
