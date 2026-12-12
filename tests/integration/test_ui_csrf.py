"""CSRF protection for the server-rendered UI."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.ui.csrf import COOKIE_NAME, HEADER_NAME

HTTP_OK = 200
HTTP_FORBIDDEN = 403


@pytest.fixture
async def client(auth_cookies) -> AsyncIterator[AsyncClient]:
    """Provide an HTTP client bound to the ASGI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        async_client.cookies.update(auth_cookies)
        yield async_client


async def test_page_exposes_token(client: AsyncClient) -> None:
    """Render the token in the page head and set the matching cookie."""
    response = await client.get("/settings")
    token = response.cookies.get(COOKIE_NAME)

    assert response.status_code == HTTP_OK
    assert token
    assert f'name="csrf-token" content="{token}"' in response.text


async def test_ui_post_without_token_is_rejected(client: AsyncClient) -> None:
    """Reject unsafe UI requests that omit the token header."""
    await client.get("/settings")

    response = await client.post("/settings/language")

    assert response.status_code == HTTP_FORBIDDEN


async def test_ui_post_with_token_is_accepted(client: AsyncClient) -> None:
    """Accept unsafe UI requests that echo the cookie token."""
    page = await client.get("/settings")
    token = page.cookies.get(COOKIE_NAME)

    response = await client.post("/settings/language", headers={HEADER_NAME: token})

    assert response.status_code == HTTP_OK
    assert response.json()["success"] is True


async def test_api_post_is_not_blocked(client: AsyncClient) -> None:
    """Leave the stateless API outside the CSRF check."""
    response = await client.post("/api/v1/sources", json={})

    assert response.status_code != HTTP_FORBIDDEN
