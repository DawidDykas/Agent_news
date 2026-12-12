"""Server-rendered translations for the UI pages."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.ui.csrf import COOKIE_NAME, HEADER_NAME

HTTP_OK = 200


@pytest.fixture
async def client(auth_cookies) -> AsyncIterator[AsyncClient]:
    """Provide an HTTP client bound to the ASGI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async_client.cookies.update(auth_cookies)
        yield async_client


@pytest.mark.parametrize(
    ("language", "label"),
    [
        ("en", 'aria-label="Toggle theme"'),
        ("pl", 'aria-label="Przełącz motyw"'),
        ("zh", 'aria-label="切换主题"'),
    ],
)
async def test_dashboard_renders_selected_language(
    client: AsyncClient, language: str, label: str,
) -> None:
    """Render the shell in the language selected by the cookie."""
    response = await client.get("/dashboard", cookies={"agent-news-language": language})

    assert response.status_code == HTTP_OK
    assert label in response.text


async def test_unknown_language_uses_supported_fallback(client: AsyncClient) -> None:
    """Ignore unsupported language cookies and render a supported language."""
    response = await client.get("/dashboard", cookies={"agent-news-language": "de"})

    labels = (
        'aria-label="Toggle theme"',
        'aria-label="Przełącz motyw"',
        'aria-label="切换主题"',
    )
    assert response.status_code == HTTP_OK
    assert any(label in response.text for label in labels)


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "Provider and language have been saved and verified"),
        ("pl", "Dostawca i język zostały zapisane i potwierdzone"),
        ("zh", "提供商和语言已保存并验证"),
    ],
)
async def test_provider_save_message_uses_ui_language(
    client: AsyncClient, language: str, expected: str, monkeypatch, db_engine,
) -> None:
    """Return the save confirmation in the language selected by the cookie."""
    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker

    from app.api import ui_routes
    from app.db.models import AppSetting

    keys = ("ai.default_provider", "ai.default_model")
    session = sessionmaker(bind=db_engine)()
    previous = {
        row.key: row.value
        for row in session.execute(select(AppSetting).where(AppSetting.key.in_(keys))).scalars()
    }
    session.close()

    class _AI:
        openai_api_key = "sk-test"
        anthropic_api_key = ""
        opencode_api_key = ""

    class _Settings:
        ai = _AI()

    monkeypatch.setattr(ui_routes, "get_settings", lambda: _Settings())

    page = await client.get("/settings", cookies={"agent-news-language": language})
    token = page.cookies.get(COOKIE_NAME)

    response = await client.post(
        "/settings/provider",
        data={"provider": "openai", "model": "gpt-4o", "language": "en"},
        headers={HEADER_NAME: token},
        cookies={"agent-news-language": language},
    )

    assert response.status_code == HTTP_OK
    assert response.json()["message"] == expected

    session = sessionmaker(bind=db_engine)()
    for key, value in previous.items():
        setting = session.get(AppSetting, key)
        if setting:
            setting.value = value
    session.commit()
    session.close()


@pytest.mark.parametrize(
    "language,expected",
    [
        ("en", "Categories - Agent News"),
        ("pl", "Kategorie - Agent News"),
        ("zh", "分类 - Agent News"),
    ],
)
async def test_page_title_follows_the_ui_language(
    client: AsyncClient, language: str, expected: str,
) -> None:
    """Every page title is translated, not hardcoded in Polish."""
    response = await client.get(
        "/categories", cookies={"agent-news-language": language},
    )

    assert f"<title>{expected}</title>" in response.text
