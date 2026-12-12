"""Static assets must be revalidated by the browser."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


async def test_static_assets_are_revalidated(client) -> None:
    for path in ("/static/js/main.js", "/static/css/app.css"):
        response = await client.get(path)

        assert response.status_code == 200, path
        assert response.headers["cache-control"] == "no-cache", path


async def test_pages_keep_their_default_cache_policy(client) -> None:
    response = await client.get("/dashboard")

    assert response.status_code == 200
    assert "cache-control" not in response.headers
