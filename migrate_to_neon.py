"""One-off: copy news.db (SQLite) into the DATABASE_URL database.

Run once with: python migrate_to_neon.py
news.db is only read. Refuses to run if the target already has articles.
"""
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

import db

TABLES = {
    "categories": ("name", "description", "position"),
    "feeds": ("name", "url", "position"),
    "articles": ("url", "source", "title_en", "content_en", "published", "title_ko", "summary_ko", "category"),
    "notion_saves": ("url", "page_url", "saved"),
}


def main() -> None:
    src = sqlite3.connect(f"{(ROOT / 'news.db').as_uri()}?mode=ro", uri=True)
    dst = db.connect()
    try:
        if dst.execute("SELECT COUNT(*) AS n FROM articles").fetchone()["n"]:
            sys.exit("대상 DB에 이미 기사가 있어 중단합니다.")
        cur = dst.cursor()
        # replace the defaults seeded by db.connect() with what was actually in use
        cur.execute("DELETE FROM categories")
        cur.execute("DELETE FROM feeds")
        for table, cols in TABLES.items():
            # order by id so that ties in position keep their order
            order = " ORDER BY id" if table in ("categories", "feeds") else ""
            rows = src.execute(f"SELECT {', '.join(cols)} FROM {table}{order}").fetchall()
            if rows:
                marks = ", ".join(["%s"] * len(cols))
                cur.executemany(f"INSERT INTO {table}({', '.join(cols)}) VALUES ({marks})", rows)
            print(f"{table}: {len(rows)}건")
        dst.commit()  # all or nothing
        print("이전 완료")
    finally:
        dst.close()
        src.close()


if __name__ == "__main__":
    main()
