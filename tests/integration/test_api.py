import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def unique_url(base: str) -> str:
    return f"{base}?test={uuid.uuid4().hex[:8]}"


class TestHealthEndpoints:
    async def test_liveness(self, async_client) -> None:
        response = await async_client.get("/api/v1/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["app"] == "Agent News"

    async def test_readiness(self, async_client) -> None:
        response = await async_client.get("/api/v1/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("ok", "degraded")
        assert "checks" in data
        assert "database" in data["checks"]
        assert "redis" in data["checks"]


class TestSourcesEndpoints:
    async def test_create_source(self, async_client) -> None:
        payload = {
            "name": "Test Source",
            "url": unique_url("https://example.com/rss"),
            "source_type": "rss",
        }
        response = await async_client.post("/api/v1/sources", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Source"
        assert data["source_type"] == "rss"
        assert data["status"] == "active"

    async def test_create_source_invalid_url(self, async_client) -> None:
        payload = {
            "name": "Test",
            "url": "not-a-url",
        }
        response = await async_client.post("/api/v1/sources", json=payload)
        assert response.status_code == 422

    async def test_list_sources(self, async_client) -> None:
        url1 = unique_url("https://example.com/1")
        url2 = unique_url("https://example.com/2")
        await async_client.post("/api/v1/sources", json={"name": "Source 1", "url": url1})
        await async_client.post("/api/v1/sources", json={"name": "Source 2", "url": url2})

        response = await async_client.get("/api/v1/sources")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2

    async def test_get_source(self, async_client) -> None:
        url = unique_url("https://example.com/rss")
        create_resp = await async_client.post(
            "/api/v1/sources",
            json={"name": "Test", "url": url},
        )
        assert create_resp.status_code == 201
        source_id = create_resp.json()["id"]

        response = await async_client.get(f"/api/v1/sources/{source_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == source_id
        assert data["name"] == "Test"

    async def test_get_nonexistent_source(self, async_client) -> None:
        response = await async_client.get("/api/v1/sources/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"

    async def test_update_source(self, async_client) -> None:
        url = unique_url("https://example.com/rss")
        create_resp = await async_client.post(
            "/api/v1/sources",
            json={"name": "Original", "url": url},
        )
        assert create_resp.status_code == 201
        source_id = create_resp.json()["id"]

        response = await async_client.patch(
            f"/api/v1/sources/{source_id}",
            json={"name": "Updated"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated"

    async def test_delete_source(self, async_client) -> None:
        url = unique_url("https://example.com/rss")
        create_resp = await async_client.post(
            "/api/v1/sources",
            json={"name": "To Delete", "url": url},
        )
        assert create_resp.status_code == 201
        source_id = create_resp.json()["id"]

        response = await async_client.delete(f"/api/v1/sources/{source_id}")
        assert response.status_code == 204

        get_resp = await async_client.get(f"/api/v1/sources/{source_id}")
        assert get_resp.status_code == 404

    async def test_toggle_source(self, async_client) -> None:
        url = unique_url("https://example.com/rss")
        create_resp = await async_client.post(
            "/api/v1/sources",
            json={"name": "Test", "url": url},
        )
        assert create_resp.status_code == 201
        source_id = create_resp.json()["id"]

        response = await async_client.post(f"/api/v1/sources/{source_id}/toggle")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "inactive"

        response2 = await async_client.post(f"/api/v1/sources/{source_id}/toggle")
        assert response2.status_code == 200
        assert response2.json()["status"] == "active"

    async def test_test_source(self, async_client) -> None:
        payload = {
            "url": "https://httpbin.org/get",
            "source_type": "html",
        }
        response = await async_client.post("/api/v1/sources/test", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "success" in data


class TestCategoriesEndpoints:
    async def test_create_category(self, async_client) -> None:
        payload = {
            "name": f"Test Category {uuid.uuid4().hex[:8]}",
            "color": "#FF0000",
            "icon": "star",
        }
        response = await async_client.post("/api/v1/categories", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == payload["name"]
        assert data["color"] == "#FF0000"
        assert data["icon"] == "star"

    async def test_list_categories(self, async_client) -> None:
        name1 = f"Cat 1 {uuid.uuid4().hex[:8]}"
        name2 = f"Cat 2 {uuid.uuid4().hex[:8]}"
        await async_client.post("/api/v1/categories", json={"name": name1})
        await async_client.post("/api/v1/categories", json={"name": name2})

        response = await async_client.get("/api/v1/categories")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2

    async def test_seed_categories(self, async_client) -> None:
        response = await async_client.post("/api/v1/categories/seed")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 9
        names = {c["name"] for c in data}
        assert "Polityka" in names
        assert "Technologia" in names


class TestAlertsEndpoints:
    async def test_list_alerts(self, async_client) -> None:
        response = await async_client.get("/api/v1/alerts")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_unresolved_count(self, async_client) -> None:
        response = await async_client.get("/api/v1/alerts/stats/unresolved-count")
        assert response.status_code == 200
        data = response.json()
        assert "unresolved_count" in data
