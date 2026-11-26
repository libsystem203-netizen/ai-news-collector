import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import Cookie, HTTPException

import db

COOKIE = "session"
SESSION_TTL = 30 * 86400
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")
MIN_PASSWORD = 8


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def validate(username: str, password: str) -> str | None:
    if not USERNAME_RE.match(username):
        return "아이디는 영문/숫자/밑줄 3~32자여야 합니다."
    if len(password) < MIN_PASSWORD:
        return f"비밀번호는 {MIN_PASSWORD}자 이상이어야 합니다."
    return None


def create_user(conn, username: str, password: str) -> int | None:
    """Returns the new user id, or None if the username is taken."""
    salt = os.urandom(16)
    try:
        cur = conn.execute(
            "INSERT INTO users(username, salt, pw_hash, created) VALUES (?,?,?,?)",
            (username, salt, _hash(password, salt), int(time.time())),
        )
    except Exception:  # UNIQUE violation
        return None
    return cur.lastrowid


def verify_user(conn, username: str, password: str) -> int | None:
    row = conn.execute("SELECT id, salt, pw_hash FROM users WHERE username=?", (username,)).fetchone()
    if row is None:
        _hash(password, b"\0" * 16)  # keep timing similar for unknown users
        return None
    return row["id"] if hmac.compare_digest(_hash(password, row["salt"]), row["pw_hash"]) else None


def create_session(conn, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    conn.execute("DELETE FROM sessions WHERE expires < ?", (now,))
    conn.execute(
        "INSERT INTO sessions(token_hash, user_id, expires) VALUES (?,?,?)",
        (_token_hash(token), user_id, now + SESSION_TTL),
    )
    return token


def delete_session(conn, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))


def current_user(session: str | None = Cookie(default=None)) -> dict:
    """FastAPI dependency: 401 unless the session cookie is valid."""
    if session:
        conn = db.connect()
        try:
            row = conn.execute(
                "SELECT u.id, u.username FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token_hash=? AND s.expires>?",
                (_token_hash(session), int(time.time())),
            ).fetchone()
        finally:
            conn.close()
        if row:
            return {"id": row["id"], "username": row["username"]}
    raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
