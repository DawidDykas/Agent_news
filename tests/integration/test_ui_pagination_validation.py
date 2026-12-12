"""Pagination parameters are validated before they reach SQL."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.mark.parametrize(
    "url",
    [
        "/alerts/partial?offset=-1",
        "/alerts/partial?limit=0",
        "/feed/partial?offset=-1",
        "/feed/partial?limit=101",
        "/articles/partial?offset=-1",
        "/articles/partial?limit=0",
    ],
)
async def test_invalid_pagination_is_rejected(client, url) -> None:
    """A negative offset used to reach Postgres and fail with a 500."""
    response = await client.get(url)

    assert response.status_code == 422, url
