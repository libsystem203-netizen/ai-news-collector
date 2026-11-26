import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "news.db"

DEFAULT_CATEGORIES = [
    ("모델/제품", "새 모델·제품·기능 출시"),
    ("연구", "논문·벤치마크·연구 결과"),
    ("개발도구", "API·SDK·프레임워크·오픈소스"),
    ("산업/비즈니스", "투자·인수·실적·기업 동향"),
    ("정책/윤리", "규제·법·안전·윤리"),
    ("기타", "위 항목에 해당하지 않는 뉴스"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    url TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title_en TEXT NOT NULL,
    content_en TEXT NOT NULL DEFAULT '',
    published INTEGER NOT NULL,
    title_ko TEXT,
    summary_ko TEXT
);
CREATE INDEX IF NOT EXISTS idx_published ON articles(published DESC);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS feeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL UNIQUE,
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notion_saves (
    url TEXT PRIMARY KEY,
    page_url TEXT NOT NULL DEFAULT '',
    saved INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    salt BLOB NOT NULL,
    pw_hash BLOB NOT NULL,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires INTEGER NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(articles)")}
    if "category" not in cols:  # migrate DBs created before categories existed
        conn.execute("ALTER TABLE articles ADD COLUMN category TEXT")
    if conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO categories(name, description, position) VALUES (?,?,?)",
            [(n, d, i) for i, (n, d) in enumerate(DEFAULT_CATEGORIES)],
        )
    if conn.execute("SELECT COUNT(*) FROM feeds").fetchone()[0] == 0:
        # first run: seed the sources from feeds.json (afterwards the DB is the source of truth)
        seed = json.loads((Path(__file__).parent / "feeds.json").read_text(encoding="utf-8"))
        conn.executemany(
            "INSERT OR IGNORE INTO feeds(name, url, position) VALUES (?,?,?)",
            [(f["name"], f["url"], i) for i, f in enumerate(seed["feeds"])],
        )
    conn.commit()
    return conn
