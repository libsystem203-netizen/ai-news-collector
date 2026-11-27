"""Clerk 세션 토큰(JWT) 검증. 로그인/회원가입은 Clerk가 처리하고, 백엔드는 토큰만 확인한다."""

import base64
import os
from functools import lru_cache

import jwt
from fastapi import Cookie, Header, HTTPException

COOKIE = "__session"  # Clerk가 설정하는 세션 토큰 쿠키


def _frontend_api() -> str:
    """publishable key(pk_test_/pk_live_ + base64('<도메인>$'))에서 Clerk Frontend API 도메인을 꺼낸다."""
    key = os.environ.get("CLERK_PUBLISHABLE_KEY") or os.environ.get("NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "")
    if not key.startswith(("pk_test_", "pk_live_")):
        raise RuntimeError("CLERK_PUBLISHABLE_KEY가 .env에 설정되지 않았습니다.")
    encoded = key.split("_", 2)[2]
    return base64.b64decode(encoded + "=" * (-len(encoded) % 4)).decode().rstrip("$")


@lru_cache(maxsize=1)
def _jwks() -> tuple[jwt.PyJWKClient, str]:
    host = _frontend_api()
    return jwt.PyJWKClient(f"https://{host}/.well-known/jwks.json", cache_keys=True), f"https://{host}"


def _verify(token: str) -> dict:
    client, issuer = _jwks()
    key = client.get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["RS256"], issuer=issuer, options={"verify_aud": False})


def current_user(
    session: str | None = Cookie(default=None, alias=COOKIE),
    authorization: str | None = Header(default=None),
) -> dict:
    """FastAPI dependency: 401 unless a valid Clerk session token is sent (cookie or Bearer)."""
    token = session
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if token:
        try:
            claims = _verify(token)
        except RuntimeError as e:  # 서버 설정 누락
            raise HTTPException(status_code=500, detail=str(e))
        except Exception:  # 만료/위조/JWKS 조회 실패 모두 미인증으로 처리
            claims = None
        if claims and claims.get("sub"):
            return {"id": claims["sub"]}
    raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
