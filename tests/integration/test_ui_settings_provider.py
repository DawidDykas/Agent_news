"""Saving an AI provider that has no credentials must be rejected."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.models import AppSetting
from app.main import app
from app.ui.csrf import COOKIE_NAME

PROVIDER_KEYS = ("ai.default_provider", "ai.default_model", "ai.summary_language")


class _AI:
    def __init__(self, openai: str = "", anthropic: str = "", opencode: str = "") -> None:
        self.openai_api_key = openai
        self.anthropic_api_key = anthropic
        self.opencode_api_key = opencode


class _Settings:
    def __init__(self, ai: _AI) -> None:
        self.ai = ai


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def saved_provider_settings(db_engine):
    session = sessionmaker(bind=db_engine)()
    snapshot = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.in_(PROVIDER_KEYS)),
        ).scalars()
    }
    session.close()
    yield snapshot
    session = sessionmaker(bind=db_engine)()
    for key, value in snapshot.items():
        setting = session.get(AppSetting, key)
        if setting:
            setting.value = value
        else:
            session.add(AppSetting(key=key, value=value))
    session.commit()
    session.close()


async def _csrf_headers(client: AsyncClient) -> dict[str, str]:
    await client.get("/dashboard")
    return {"X-CSRF-Token": client.cookies[COOKIE_NAME]}


async def test_unconfigured_provider_is_rejected(
    client, db_engine, monkeypatch, saved_provider_settings,
) -> None:
    from app.api import ui_routes

    monkeypatch.setattr(ui_routes, "get_settings", lambda: _Settings(_AI()))

    session = sessionmaker(bind=db_engine)()
    before = session.get(AppSetting, "ai.default_provider")
    before_value = before.value if before else None
    session.close()

    response = await client.post(
        "/settings/provider",
        data={"provider": "openai", "model": "gpt-4o", "language": "en"},
        headers=await _csrf_headers(client),
    )

    assert response.status_code == 422
    assert "Brak klucza API" in response.json()["detail"]
    session = sessionmaker(bind=db_engine)()
    stored = session.get(AppSetting, "ai.default_provider")
    session.close()
    assert (stored.value if stored else None) == before_value


async def test_configured_provider_is_saved(
    client, db_engine, monkeypatch, saved_provider_settings,
) -> None:
    from app.api import ui_routes

    monkeypatch.setattr(
        ui_routes, "get_settings", lambda: _Settings(_AI(openai="sk-test")),
    )

    response = await client.post(
        "/settings/provider",
        data={"provider": "openai", "model": "gpt-4o", "language": "en"},
        headers=await _csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["settings"]["provider"] == "openai"
