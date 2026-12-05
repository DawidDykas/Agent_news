"""Server-rendered translations for the UI pages."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

HTTP_OK = 200


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Provide an HTTP client bound to the ASGI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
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
