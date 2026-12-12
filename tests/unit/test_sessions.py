"""Signed session cookies: signing, expiry and cookie attributes."""

import time

from starlette.responses import Response

from app.auth.session import SessionCodec
from app.config import SecuritySettings


def codec(**overrides) -> SessionCodec:
    return SessionCodec(SecuritySettings(secret_key="k" * 64, **overrides))


def test_round_trip_returns_the_user_id() -> None:
    token = codec().dumps("6f1c1a3e-0000-4000-8000-000000000001")

    session = codec().loads(token)

    assert session is not None
    assert session.user_id == "6f1c1a3e-0000-4000-8000-000000000001"


def test_tampered_and_missing_tokens_are_rejected() -> None:
    token = codec().dumps("user-1")

    assert codec().loads(token[:-3] + "abc") is None
    assert codec().loads(None) is None
    assert codec().loads("") is None


def test_token_signed_with_another_key_is_rejected() -> None:
    foreign = SessionCodec(SecuritySettings(secret_key="z" * 64)).dumps("user-1")

    assert codec().loads(foreign) is None


def test_expired_token_is_rejected() -> None:
    # itsdangerous compares whole seconds, so wait one before asserting.
    expired = codec(session_ttl_days=0)
    token = expired.dumps("user-1")
    time.sleep(1.05)

    assert expired.loads(token) is None


def test_cookie_attributes_from_settings() -> None:
    response = Response()
    codec(cookie_secure=True).set_cookie(response, "user-1")

    header = response.headers["set-cookie"]
    assert "HttpOnly" in header
    assert "SameSite=lax" in header
    assert "Secure" in header
    assert "Path=/" in header
    assert "Max-Age=604800" in header


def test_clear_cookie_expires_it() -> None:
    response = Response()
    codec().clear_cookie(response)

    header = response.headers["set-cookie"]
    assert "agent-news-session=" in header
    assert "expires=" in header.lower() or "Max-Age=0" in header
