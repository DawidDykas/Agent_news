"""The article table refreshes itself when the AI queue drains."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


async def test_page_wires_the_table_to_the_queue_event(client, auth_cookies) -> None:
    client.cookies.update(auth_cookies)

    response = await client.get("/articles")

    assert response.status_code == 200
    assert 'data-offset="0"' in response.text
    assert 'hx-trigger="queue:changed' not in response.text


async def test_partial_keeps_the_event_and_the_offset(client, auth_cookies) -> None:
    client.cookies.update(auth_cookies)

    response = await client.get("/articles/partial", params={"offset": 20, "limit": 20})

    assert response.status_code == 200
    assert 'data-offset="20"' in response.text
    assert 'hx-trigger="queue:changed' not in response.text


async def test_articles_script_refreshes_on_the_queue_event(client) -> None:
    script = await client.get("/static/js/pages/articles.js")

    assert script.status_code == 200
    assert "queue:changed" in script.text
    assert "dataset.offset" in script.text
