"""General scraper settings are stored, rendered and consumed."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from app.db.models import AppSetting
from app.main import app
from app.services.scraper_settings import get_scraper_defaults
from app.ui.csrf import COOKIE_NAME

KEYS = ("scraper.default_fetch_interval_minutes", "scraper.user_agent")


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def clean_scraper_settings(db_engine):
    session = sessionmaker(bind=db_engine)()
    previous = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.in_(KEYS)),
        ).scalars()
    }
    session.execute(delete(AppSetting).where(AppSetting.key.in_(KEYS)))
    session.commit()
    session.close()
    yield
    session = sessionmaker(bind=db_engine)()
    session.execute(delete(AppSetting).where(AppSetting.key.in_(KEYS)))
    for key, value in previous.items():
        session.add(AppSetting(key=key, value=value))
    session.commit()
    session.close()


async def _csrf_header(client: AsyncClient) -> dict[str, str]:
    await client.get("/dashboard")
    return {"X-CSRF-Token": client.cookies[COOKIE_NAME]}


async def test_general_settings_round_trip(
    client, db_engine, clean_scraper_settings,
) -> None:
    user_agent = f"AgentNews-test/{uuid.uuid4().hex[:6]}"

    response = await client.post(
        "/settings/form",
        data={
            "fetch_interval_minutes": "45",
            "user_agent": user_agent,
            "report_recipient": "",
        },
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    stored = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.in_(KEYS)),
        ).scalars()
    }
    assert stored["scraper.default_fetch_interval_minutes"] == "45"
    assert stored["scraper.user_agent"] == user_agent
    defaults = get_scraper_defaults(session)
    session.close()
    assert defaults.fetch_interval_minutes == 45
    assert defaults.user_agent == user_agent

    page = await client.get("/settings")
    assert 'value="45"' in page.text
    assert user_agent in page.text


async def test_invalid_interval_is_rejected(
    client, clean_scraper_settings,
) -> None:
    response = await client.post(
        "/settings/form",
        data={"fetch_interval_minutes": "0", "user_agent": "AgentNews/1.0"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 422
    assert "Interwał pobierania" in response.json()["detail"]


async def test_saving_the_form_keeps_the_selected_provider(
    client, db_engine, clean_scraper_settings,
) -> None:
    """The general form must not fall back to openai/gpt-4o when it omits AI fields."""
    session = sessionmaker(bind=db_engine)()
    before = {
        key: (session.get(AppSetting, key).value if session.get(AppSetting, key) else None)
        for key in ("ai.default_provider", "ai.default_model")
    }
    session.close()

    response = await client.post(
        "/settings/form",
        data={"fetch_interval_minutes": "60", "user_agent": "AgentNews/1.0"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    after = {
        key: (session.get(AppSetting, key).value if session.get(AppSetting, key) else None)
        for key in before
    }
    session.close()
    assert after == before
