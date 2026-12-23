"""Senha do app e sessão de quem entrou."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response

from app import db

COOKIE = "vagas_session"
SESSION_DAYS = 30
LOCAL_PASSWORD = "vagas-local"


def password_ready() -> bool:
    return bool(_expected_password())


def password_matches(given: str) -> bool:
    expected = _expected_password()
    if not expected or not given:
        return False
    left = hashlib.sha256(given.encode("utf-8")).digest()
    right = hashlib.sha256(expected.encode("utf-8")).digest()
    return hmac.compare_digest(left, right)


def session_valid(request: Request) -> bool:
    token = request.cookies.get(COOKIE, "")
    if not token:
        return False
    return db.session_exists(_hash(token))


def open_session() -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    db.save_session(_hash(token), expires.isoformat())
    return token


def close_session(request: Request) -> None:
    token = request.cookies.get(COOKIE, "")
    if token:
        db.delete_session(_hash(token))


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=bool(os.getenv("CURSOR_APP_ID", "").strip()),
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")


def _expected_password() -> str:
    value = os.getenv("ADMIN_PASSWORD", "").strip()
    if value:
        return value
    if os.getenv("CURSOR_APP_ID", "").strip():
        return ""
    return LOCAL_PASSWORD


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
