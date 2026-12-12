"""Alerts management page."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

HTTP_OK = 200


@pytest.fixture
async def client(auth_cookies) -> AsyncIterator[AsyncClient]:
    """Provide an HTTP client bound to the ASGI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async_client.cookies.update(auth_cookies)
        yield async_client


async def test_alerts_page_renders(client: AsyncClient) -> None:
    """Render the alerts page with its HTMX table container."""
    response = await client.get("/alerts", cookies={"agent-news-language": "en"})

    assert response.status_code == HTTP_OK
    assert 'id="alerts-list"' in response.text


async def test_alerts_partial_renders(client: AsyncClient) -> None:
    """Render the alert table fragment used by HTMX filters."""
    response = await client.get(
        "/alerts/partial",
        params={"status": "unresolved", "severity": "warning"},
    )

    assert response.status_code == HTTP_OK
    assert 'id="alerts-list"' in response.text
