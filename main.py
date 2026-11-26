import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")  # before importing modules that read env vars

from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

import auth
import collector
import db
import notion
import summarizer

app = FastAPI(title="AI News Collector")
STATIC = Path(__file__).parent / "static"
MAX_SUMMARIES_PER_REFRESH = 30


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


class Credentials(BaseModel):
    username: str
    password: str


def _set_session(response: Response, token: str) -> None:
    response.set_cookie(
        auth.COOKIE, token, max_age=auth.SESSION_TTL, httponly=True, samesite="lax", path="/"
    )


@app.post("/api/signup")
def signup(body: Credentials, response: Response):
    error = auth.validate(body.username, body.password)
    if error:
        raise HTTPException(status_code=400, detail=error)
    conn = db.connect()
    try:
        user_id = auth.create_user(conn, body.username, body.password)
        if user_id is None:
            raise HTTPException(status_code=409, detail="이미 사용 중인 아이디입니다.")
        _set_session(response, auth.create_session(conn, user_id))
        conn.commit()
    finally:
        conn.close()
    return {"username": body.username}


@app.post("/api/login")
def login(body: Credentials, response: Response):
    conn = db.connect()
    try:
        user_id = auth.verify_user(conn, body.username, body.password)
        if user_id is None:
            raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 올바르지 않습니다.")
        _set_session(response, auth.create_session(conn, user_id))
        conn.commit()
    finally:
        conn.close()
    return {"username": body.username}


@app.post("/api/logout")
def logout(response: Response, session: str | None = Cookie(default=None)):
    if session:
        conn = db.connect()
        try:
            auth.delete_session(conn, session)
            conn.commit()
        finally:
            conn.close()
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(auth.current_user)):
    return {"username": user["username"]}


@app.get("/api/news", dependencies=[Depends(auth.current_user)])
def news():
    cfg = collector.load_config()
    cutoff = int(time.time()) - cfg.get("max_age_days", 7) * 86400
    conn = db.connect()
    try:
        rows = conn.execute(
            "SELECT * FROM articles WHERE published >= ? ORDER BY published DESC", (cutoff,)
        ).fetchall()
        cats = conn.execute(
            "SELECT id, name, description FROM categories ORDER BY position, id"
        ).fetchall()
        saved = {r["url"]: r["page_url"] for r in conn.execute("SELECT url, page_url FROM notion_saves")}
        feeds = conn.execute("SELECT id, name, url FROM feeds ORDER BY position, id").fetchall()
    finally:
        conn.close()
    return {
        "summarizer": summarizer.available(),
        "notion": notion.configured(),
        "categories": [dict(c) for c in cats],
        "feeds": [dict(f) for f in feeds],
        "articles": [
            {
                "url": r["url"],
                "source": r["source"],
                "title": r["title_ko"] or r["title_en"],
                "title_en": r["title_en"],
                "summary": r["summary_ko"] or (r["content_en"][:200] + "…" if r["content_en"] else ""),
                "summarized": bool(r["summary_ko"]),
                "category": r["category"] or "미분류",
                "published": r["published"],
                "notion_saved": r["url"] in saved,
                "notion_url": saved.get(r["url"], ""),
            }
            for r in rows
        ],
    }


class NotionSaveIn(BaseModel):
    url: str


@app.post("/api/notion/save", dependencies=[Depends(auth.current_user)])
def save_to_notion(body: NotionSaveIn):
    if not notion.configured():
        raise HTTPException(
            status_code=503,
            detail="Notion이 설정되지 않았습니다. NOTION_TOKEN, NOTION_DATABASE_ID 환경변수를 설정하세요.",
        )
    conn = db.connect()
    try:
        done = conn.execute("SELECT page_url FROM notion_saves WHERE url=?", (body.url,)).fetchone()
        if done:  # already saved: don't create a duplicate page
            return {"page_url": done["page_url"], "already": True}
        r = conn.execute("SELECT * FROM articles WHERE url=?", (body.url,)).fetchone()
        if r is None:
            raise HTTPException(status_code=404, detail="기사를 찾을 수 없습니다.")
        article = {
            "url": r["url"],
            "source": r["source"],
            "title": r["title_ko"] or r["title_en"],
            "title_en": r["title_en"],
            "summary": r["summary_ko"] or r["content_en"][:500],
            "category": r["category"] or "",
            "date": time.strftime("%Y-%m-%d", time.localtime(r["published"])),
        }
        try:
            page_url = notion.save_article(article)
        except notion.NotionError as e:
            raise HTTPException(status_code=e.status, detail=str(e))
        conn.execute(
            "INSERT OR REPLACE INTO notion_saves(url, page_url, saved) VALUES (?,?,?)",
            (body.url, page_url, int(time.time())),
        )
        conn.commit()
        return {"page_url": page_url, "already": False}
    finally:
        conn.close()


class CategoryIn(BaseModel):
    name: str
    description: str = ""


RESERVED_CATEGORY = "미분류"


def _clean_category(body: CategoryIn) -> tuple[str, str]:
    name, desc = body.name.strip(), body.description.strip()
    if not 1 <= len(name) <= 20:
        raise HTTPException(status_code=400, detail="카테고리 이름은 1~20자여야 합니다.")
    if name == RESERVED_CATEGORY:
        raise HTTPException(status_code=400, detail=f"'{RESERVED_CATEGORY}'는 예약된 이름입니다.")
    if len(desc) > 100:
        raise HTTPException(status_code=400, detail="설명은 100자 이하여야 합니다.")
    return name, desc


@app.post("/api/categories", dependencies=[Depends(auth.current_user)])
def add_category(body: CategoryIn):
    name, desc = _clean_category(body)
    conn = db.connect()
    try:
        try:
            cur = conn.execute(
                "INSERT INTO categories(name, description, position) "
                "VALUES (?, ?, (SELECT COALESCE(MAX(position), -1) + 1 FROM categories))",
                (name, desc),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="이미 있는 카테고리 이름입니다.")
        conn.commit()
        return {"id": cur.lastrowid, "name": name, "description": desc}
    finally:
        conn.close()


@app.put("/api/categories/{category_id}", dependencies=[Depends(auth.current_user)])
def update_category(category_id: int, body: CategoryIn):
    name, desc = _clean_category(body)
    conn = db.connect()
    try:
        old = conn.execute("SELECT name FROM categories WHERE id=?", (category_id,)).fetchone()
        if old is None:
            raise HTTPException(status_code=404, detail="카테고리를 찾을 수 없습니다.")
        try:
            conn.execute(
                "UPDATE categories SET name=?, description=? WHERE id=?", (name, desc, category_id)
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="이미 있는 카테고리 이름입니다.")
        if name != old["name"]:  # keep existing articles attached to the renamed category
            conn.execute("UPDATE articles SET category=? WHERE category=?", (name, old["name"]))
        conn.commit()
        return {"id": category_id, "name": name, "description": desc}
    finally:
        conn.close()


@app.delete("/api/categories/{category_id}", dependencies=[Depends(auth.current_user)])
def delete_category(category_id: int):
    conn = db.connect()
    try:
        old = conn.execute("SELECT name FROM categories WHERE id=?", (category_id,)).fetchone()
        if old is None:
            raise HTTPException(status_code=404, detail="카테고리를 찾을 수 없습니다.")
        conn.execute("DELETE FROM categories WHERE id=?", (category_id,))
        # articles in a deleted category fall back to "미분류"
        moved = conn.execute(
            "UPDATE articles SET category=NULL WHERE category=?", (old["name"],)
        ).rowcount
        conn.commit()
        return {"deleted": old["name"], "unclassified": moved}
    finally:
        conn.close()


def _summarize_row(row, cats) -> tuple[str, dict | None, str | None]:
    try:
        return row["url"], summarizer.summarize(row["title_en"], row["content_en"], cats), None
    except Exception as e:  # one failed article must not abort the batch
        return row["url"], None, f"{row['title_en'][:40]}: {e}"


class FeedIn(BaseModel):
    name: str
    url: str


def _clean_feed(body: FeedIn) -> tuple[str, str]:
    name, url = body.name.strip(), body.url.strip()
    if not 1 <= len(name) <= 40:
        raise HTTPException(status_code=400, detail="소스 이름은 1~40자여야 합니다.")
    if not url.lower().startswith(("http://", "https://")) or len(url) > 500:
        raise HTTPException(status_code=400, detail="RSS 주소는 http:// 또는 https://로 시작해야 합니다.")
    return name, url


@app.post("/api/feeds", dependencies=[Depends(auth.current_user)])
def add_feed(body: FeedIn):
    name, url = _clean_feed(body)
    conn = db.connect()
    try:
        try:
            cur = conn.execute(
                "INSERT INTO feeds(name, url, position) "
                "VALUES (?, ?, (SELECT COALESCE(MAX(position), -1) + 1 FROM feeds))",
                (name, url),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="이미 등록된 소스 이름 또는 주소입니다.")
        conn.commit()
        return {"id": cur.lastrowid, "name": name, "url": url}
    finally:
        conn.close()


@app.put("/api/feeds/{feed_id}", dependencies=[Depends(auth.current_user)])
def update_feed(feed_id: int, body: FeedIn):
    name, url = _clean_feed(body)
    conn = db.connect()
    try:
        old = conn.execute("SELECT name FROM feeds WHERE id=?", (feed_id,)).fetchone()
        if old is None:
            raise HTTPException(status_code=404, detail="소스를 찾을 수 없습니다.")
        try:
            conn.execute("UPDATE feeds SET name=?, url=? WHERE id=?", (name, url, feed_id))
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="이미 등록된 소스 이름 또는 주소입니다.")
        if name != old["name"]:  # keep stored articles under the renamed source
            conn.execute("UPDATE articles SET source=? WHERE source=?", (name, old["name"]))
        conn.commit()
        return {"id": feed_id, "name": name, "url": url}
    finally:
        conn.close()


@app.delete("/api/feeds/{feed_id}", dependencies=[Depends(auth.current_user)])
def delete_feed(feed_id: int, purge: bool = False):
    """Remove a source. Its stored articles are kept unless purge=true."""
    conn = db.connect()
    try:
        old = conn.execute("SELECT name FROM feeds WHERE id=?", (feed_id,)).fetchone()
        if old is None:
            raise HTTPException(status_code=404, detail="소스를 찾을 수 없습니다.")
        conn.execute("DELETE FROM feeds WHERE id=?", (feed_id,))
        removed = 0
        if purge:
            removed = conn.execute("DELETE FROM articles WHERE source=?", (old["name"],)).rowcount
        conn.commit()
        return {"deleted": old["name"], "articles_removed": removed}
    finally:
        conn.close()


MAX_RECLASSIFY = 100


class ReclassifyIn(BaseModel):
    scope: str = "unclassified"  # "unclassified" | "all"


def _classify_row(row, cats) -> tuple[str, str | None, str | None]:
    try:
        return row["url"], summarizer.classify(row["title_ko"], row["summary_ko"], cats), None
    except Exception as e:
        return row["url"], None, f"{(row['title_ko'] or '')[:40]}: {e}"


@app.post("/api/reclassify", dependencies=[Depends(auth.current_user)])
def reclassify(body: ReclassifyIn):
    """Re-run category classification on already-translated articles."""
    if body.scope not in ("unclassified", "all"):
        raise HTTPException(status_code=400, detail="scope는 unclassified 또는 all 이어야 합니다.")
    if not summarizer.available():
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY가 설정되지 않아 분류할 수 없습니다.")
    conn = db.connect()
    try:
        cats = [
            (c["name"], c["description"])
            for c in conn.execute("SELECT name, description FROM categories ORDER BY position, id")
        ]
        if not cats:
            raise HTTPException(status_code=400, detail="카테고리가 없습니다. 먼저 카테고리를 추가하세요.")
        where = "summary_ko IS NOT NULL" + (" AND category IS NULL" if body.scope == "unclassified" else "")
        rows = conn.execute(
            f"SELECT url, title_ko, summary_ko FROM articles WHERE {where} ORDER BY published DESC LIMIT ?",
            (MAX_RECLASSIFY,),
        ).fetchall()
        changed, errors = 0, []
        with ThreadPoolExecutor(max_workers=4) as pool:
            for url, category, err in pool.map(lambda r: _classify_row(r, cats), rows):
                if err:
                    errors.append(err)
                    continue
                cur = conn.execute(
                    "UPDATE articles SET category=? WHERE url=? AND category IS NOT ?", (category, url, category)
                )
                changed += cur.rowcount
        conn.commit()
        remaining = conn.execute(
            f"SELECT COUNT(*) FROM articles WHERE {where}"
        ).fetchone()[0] if body.scope == "unclassified" else 0
        return {"checked": len(rows), "changed": changed, "errors": errors, "limited": len(rows) == MAX_RECLASSIFY, "remaining": remaining}
    finally:
        conn.close()


@app.post("/api/refresh", dependencies=[Depends(auth.current_user)])
def refresh():
    conn = db.connect()
    try:
        feeds = [dict(f) for f in conn.execute("SELECT name, url FROM feeds ORDER BY position, id")]
    finally:
        conn.close()
    articles, errors = collector.collect(feeds)
    conn = db.connect()
    try:
        before = conn.total_changes
        conn.executemany(
            "INSERT OR IGNORE INTO articles(url, source, title_en, content_en, published) "
            "VALUES (:url, :source, :title_en, :content_en, :published)",
            articles,
        )
        new_count = conn.total_changes - before
        conn.commit()

        summarized = 0
        if summarizer.available():
            pending = conn.execute(
                "SELECT * FROM articles WHERE summary_ko IS NULL ORDER BY published DESC LIMIT ?",
                (MAX_SUMMARIES_PER_REFRESH,),
            ).fetchall()
            cats = [
                (c["name"], c["description"])
                for c in conn.execute("SELECT name, description FROM categories ORDER BY position, id")
            ]
            with ThreadPoolExecutor(max_workers=4) as pool:
                for url, result, err in pool.map(lambda r: _summarize_row(r, cats), pending):
                    if err:
                        errors.append(err)
                    elif result:
                        conn.execute(
                            "UPDATE articles SET title_ko=?, summary_ko=?, category=? WHERE url=?",
                            (result["title_ko"], result["summary_ko"], result["category"], url),
                        )
                        summarized += 1
            conn.commit()
        else:
            errors.append("ANTHROPIC_API_KEY가 설정되지 않아 번역/요약을 건너뛰었습니다.")
    finally:
        conn.close()
    return {"new": new_count, "summarized": summarized, "errors": errors}
