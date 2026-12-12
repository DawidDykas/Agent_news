"""Changing the operator password from the settings page."""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.auth.passwords import hash_password, verify_password
from app.db.models.user import User
from app.db.repositories.user import UserRepository
from app.main import app

PASSWORD = "the-original-password"
NEW_PASSWORD = "the-replacement-password"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def account(db_engine):
    session = sessionmaker(bind=db_engine)()
    username = f"pwd-{uuid.uuid4().hex[:8]}"
    user = UserRepository(session).create_user(
        username=username,
        password_hash=hash_password(PASSWORD),
    )
    session.commit()
    identifier = str(user.id)
    session.close()
    try:
        yield identifier
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(User).where(User.id == identifier))
        session.commit()
        session.close()


async def _sign_in(client: AsyncClient, account_id: str) -> None:
    from app.auth.session import get_codec

    codec = get_codec()
    client.cookies.set(codec.cookie_name, codec.dumps(account_id))
    await client.get("/settings")


async def _change(client: AsyncClient, **fields) -> object:
    await client.get("/settings")
    return await client.post(
        "/settings/password",
        data={"csrf_token": client.cookies.get("agent-news-csrf"), **fields},
    )


async def test_password_change_updates_the_hash(client, account, db_engine) -> None:
    await _sign_in(client, account)

    response = await _change(
        client,
        current_password=PASSWORD,
        new_password=NEW_PASSWORD,
        repeat_password=NEW_PASSWORD,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/settings?pwd=changed"

    session = sessionmaker(bind=db_engine)()
    user = session.get(User, account)
    assert verify_password(NEW_PASSWORD, user.password_hash) is True
    assert verify_password(PASSWORD, user.password_hash) is False
    session.close()


async def test_wrong_current_password_is_refused(client, account, db_engine) -> None:
    await _sign_in(client, account)

    response = await _change(
        client,
        current_password="not-the-password",
        new_password=NEW_PASSWORD,
        repeat_password=NEW_PASSWORD,
    )

    assert response.headers["location"] == "/settings?pwd=wrong"
    session = sessionmaker(bind=db_engine)()
    assert verify_password(PASSWORD, session.get(User, account).password_hash) is True
    session.close()


async def test_mismatch_and_weak_passwords_are_refused(client, account) -> None:
    await _sign_in(client, account)

    mismatch = await _change(
        client,
        current_password=PASSWORD,
        new_password=NEW_PASSWORD,
        repeat_password=NEW_PASSWORD + "x",
    )
    weak = await _change(
        client,
        current_password=PASSWORD,
        new_password="short",
        repeat_password="short",
    )

    assert mismatch.headers["location"] == "/settings?pwd=mismatch"
    assert weak.headers["location"] == "/settings?pwd=weak"


async def test_missing_csrf_is_refused(client, account, db_engine) -> None:
    await _sign_in(client, account)

    response = await client.post(
        "/settings/password",
        data={
            "current_password": PASSWORD,
            "new_password": NEW_PASSWORD,
            "repeat_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 403
    session = sessionmaker(bind=db_engine)()
    assert verify_password(PASSWORD, session.get(User, account).password_hash) is True
    session.close()


async def test_settings_page_renders_the_outcome(client, account) -> None:
    await _sign_in(client, account)

    page = await client.get("/settings?pwd=changed")

    assert page.status_code == 200
    assert "Password changed" in page.text
