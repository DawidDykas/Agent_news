"""End-to-end behaviour of the login form, session cookie and logout."""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.api import ui_routes
from app.auth.passwords import hash_password
from app.db.models.user import User
from app.db.repositories.user import UserRepository
from app.main import app

PASSWORD = "a-long-enough-password"


@pytest.fixture
async def anon_client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def account(db_engine):
    session = sessionmaker(bind=db_engine)()
    username = f"login-{uuid.uuid4().hex[:8]}"
    user = UserRepository(session).create_user(
        username=username,
        password_hash=hash_password(PASSWORD),
    )
    session.commit()
    identifier = str(user.id)
    session.close()
    ui_routes._login_throttle().reset(f"{username.lower()}|127.0.0.1")
    try:
        yield {"username": username, "id": identifier}
    finally:
        ui_routes._login_throttle().reset(f"{username.lower()}|127.0.0.1")
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(User).where(User.id == identifier))
        session.commit()
        session.close()


async def _token(client: AsyncClient) -> str:
    await client.get("/login")
    return client.cookies.get("agent-news-csrf")


async def _submit(client: AsyncClient, username: str, password: str, **extra) -> object:
    return await client.post(
        "/login",
        data={
            "csrf_token": await _token(client),
            "username": username,
            "password": password,
            "next": "/dashboard",
            **extra,
        },
    )


async def test_login_page_is_public_and_carries_a_csrf_field(anon_client) -> None:
    response = await anon_client.get("/login")

    assert response.status_code == 200
    assert 'name="csrf_token"' in response.text
    assert 'name="username"' in response.text
    assert 'name="password"' in response.text


async def test_dashboard_requires_a_session(anon_client) -> None:
    response = await anon_client.get("/dashboard")

    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=/dashboard"


async def test_api_requires_a_session(anon_client) -> None:
    response = await anon_client.get("/api/v1/articles")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


async def test_wrong_password_is_rejected_without_a_cookie(anon_client, account) -> None:
    response = await _submit(anon_client, account["username"], "wrong-password-here")

    assert response.status_code == 401
    assert "Invalid username or password" in response.text
    assert anon_client.cookies.get("agent-news-session") is None


async def test_unknown_user_is_rejected(anon_client) -> None:
    response = await _submit(anon_client, "does-not-exist", PASSWORD)

    assert response.status_code == 401
    assert anon_client.cookies.get("agent-news-session") is None


async def test_post_without_csrf_is_refused(anon_client, account) -> None:
    response = await anon_client.post(
        "/login",
        data={"username": account["username"], "password": PASSWORD},
    )

    assert response.status_code == 403


async def test_successful_login_opens_the_dashboard(anon_client, account) -> None:
    response = await _submit(anon_client, account["username"], PASSWORD)

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"
    assert anon_client.cookies.get("agent-news-session")

    dashboard = await anon_client.get("/dashboard")
    assert dashboard.status_code == 200
    assert account["username"] in dashboard.text


async def test_session_cookie_is_httponly_and_lax(anon_client, account) -> None:
    response = await _submit(anon_client, account["username"], PASSWORD)

    header = response.headers["set-cookie"]
    assert "HttpOnly" in header
    assert "SameSite=lax" in header


async def test_logout_clears_the_session(anon_client, account) -> None:
    await _submit(anon_client, account["username"], PASSWORD)
    token = anon_client.cookies.get("agent-news-csrf")

    response = await anon_client.post("/logout", data={"csrf_token": token})

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert not anon_client.cookies.get("agent-news-session")
    assert (await anon_client.get("/dashboard")).status_code == 303


async def test_signed_in_operator_skips_the_login_page(anon_client, account) -> None:
    await _submit(anon_client, account["username"], PASSWORD)

    response = await anon_client.get("/login")

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


async def test_external_next_target_is_ignored(anon_client, account) -> None:
    response = await anon_client.post(
        "/login",
        data={
            "csrf_token": await _token(anon_client),
            "username": account["username"],
            "password": PASSWORD,
            "next": "//evil.example/steal",
        },
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


async def test_repeated_failures_are_throttled(anon_client, account) -> None:
    responses = [
        await _submit(anon_client, account["username"], "wrong-password-here")
        for _ in range(5)
    ]
    blocked = await _submit(anon_client, account["username"], PASSWORD)

    assert all(r.status_code == 401 for r in responses)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    assert anon_client.cookies.get("agent-news-session") is None


async def test_disabled_account_cannot_sign_in(anon_client, account, db_engine) -> None:
    session = sessionmaker(bind=db_engine)()
    user = session.get(User, account["id"])
    user.is_active = False
    session.commit()
    session.close()

    response = await _submit(anon_client, account["username"], PASSWORD)

    assert response.status_code == 401
    assert anon_client.cookies.get("agent-news-session") is None
