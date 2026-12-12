import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def async_client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.cookies.update(auth_cookies)
        yield client


async def _list_ids(client: AsyncClient, url: str) -> set[str]:
    response = await client.get(url)
    if response.status_code != 200:
        return set()
    data = response.json()
    items = data if isinstance(data, list) else data.get("items", [])
    return {item["id"] for item in items}


@pytest.fixture(autouse=True)
async def _cleanup_created_resources(async_client):
    before_sources = await _list_ids(async_client, "/api/v1/sources?limit=100")
    before_categories = await _list_ids(async_client, "/api/v1/categories?limit=100")
    yield
    for source_id in await _list_ids(async_client, "/api/v1/sources?limit=100"):
        if source_id not in before_sources:
            await async_client.delete(f"/api/v1/sources/{source_id}")
    for category_id in await _list_ids(async_client, "/api/v1/categories?limit=100"):
        if category_id not in before_categories:
            await async_client.delete(f"/api/v1/categories/{category_id}")


def unique_url(base: str) -> str:
    return f"{base}?test={uuid.uuid4().hex[:8]}"


def insert_article(db_engine, source_id: str, category_id: str | None = None) -> str:
    from datetime import UTC, datetime

    from sqlalchemy.orm import sessionmaker

    from app.db.models import Article, ArticleCategory, Summary

    session = sessionmaker(bind=db_engine)()
    try:
        article = Article(
            source_id=source_id,
            title="Test article for API",
            url=f"https://example.com/article/{uuid.uuid4().hex[:8]}",
            content="<p>Test content</p>",
            fetched_at=datetime.now(UTC),
        )
        session.add(article)
        session.flush()
        session.add(
            Summary(
                article_id=str(article.id),
                model_provider="test",
                model_name="test-model",
                summary_text="Test summary text",
                key_points=["point 1"],
            )
        )
        if category_id:
            session.add(
                ArticleCategory(article_id=str(article.id), category_id=category_id, assigned_by="test")
            )
        session.commit()
        return str(article.id)
    finally:
        session.close()


def insert_alert(db_engine, source_id: str) -> str:
    from sqlalchemy.orm import sessionmaker

    from app.db.models.alert import AlertSeverity, AlertType
    from app.db.repositories.alert import AlertRepository

    session = sessionmaker(bind=db_engine)()
    try:
        alert = AlertRepository(session).create_alert(
            alert_type=AlertType.FETCH_FAILED,
            severity=AlertSeverity.WARNING,
            message="Test alert",
            source_id=source_id,
        )
        session.commit()
        return str(alert.id)
    finally:
        session.close()


async def create_source_with_article(client: AsyncClient, db_engine) -> tuple[str, str]:
    create_resp = await client.post(
        "/api/v1/sources",
        json={"name": "Article Src", "url": unique_url("https://example.com/art-src")},
    )
    assert create_resp.status_code == 201
    source_id = create_resp.json()["id"]
    # The deployed beat polls this database: stamp the fake source so it is not
    # due immediately and cannot emit DNS alerts during the suite.
    from datetime import UTC, datetime

    from sqlalchemy import update
    from sqlalchemy.orm import sessionmaker

    from app.db.models import Source

    session = sessionmaker(bind=db_engine)()
    session.execute(
        update(Source)
        .where(Source.id == source_id)
        .values(last_fetched_at=datetime.now(UTC)),
    )
    session.commit()
    session.close()
    return source_id, insert_article(db_engine, source_id)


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


class TestArticlesEndpoints:
    async def test_get_article(self, async_client, db_engine) -> None:
        _, article_id = await create_source_with_article(async_client, db_engine)

        response = await async_client.get(f"/api/v1/articles/{article_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == article_id
        assert data["title"] == "Test article for API"
        assert data["content"] == "<p>Test content</p>"

    async def test_list_articles_resolves_source_name(
        self, async_client, db_engine,
    ) -> None:
        source, article_id = await create_source_with_article(async_client, db_engine)
        source_name = (
            await async_client.get(f"/api/v1/sources/{source}")
        ).json()["name"]

        response = await async_client.get("/api/v1/articles?limit=100")

        assert response.status_code == 200
        item = next(a for a in response.json() if a["id"] == article_id)
        assert item["source_name"] == source_name

    async def test_delete_article(self, async_client, db_engine) -> None:
        _, article_id = await create_source_with_article(async_client, db_engine)

        response = await async_client.delete(f"/api/v1/articles/{article_id}")
        assert response.status_code == 204

        get_resp = await async_client.get(f"/api/v1/articles/{article_id}")
        assert get_resp.status_code == 404

    async def test_get_nonexistent_article(self, async_client) -> None:
        response = await async_client.get("/api/v1/articles/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"

    async def test_delete_nonexistent_article(self, async_client) -> None:
        response = await async_client.delete("/api/v1/articles/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"


class TestSourceCategoryCascade:
    async def test_delete_source_with_articles(self, async_client, db_engine) -> None:
        source_id, article_id = await create_source_with_article(async_client, db_engine)

        response = await async_client.delete(f"/api/v1/sources/{source_id}")
        assert response.status_code == 204

        get_resp = await async_client.get(f"/api/v1/articles/{article_id}")
        assert get_resp.status_code == 404

    async def test_delete_category_with_article_links(self, async_client, db_engine) -> None:
        cat_resp = await async_client.post(
            "/api/v1/categories",
            json={"name": f"Cascade Cat {uuid.uuid4().hex[:8]}"},
        )
        assert cat_resp.status_code == 201
        category_id = cat_resp.json()["id"]
        source_id, article_id = await create_source_with_article(async_client, db_engine)
        insert_article(db_engine, source_id, category_id=category_id)

        response = await async_client.delete(f"/api/v1/categories/{category_id}")
        assert response.status_code == 204

        article_resp = await async_client.get(f"/api/v1/articles/{article_id}")
        assert article_resp.status_code == 200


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

    async def test_create_category_keeps_processing_settings(
        self, async_client,
    ) -> None:
        payload = {
            "name": f"Priority Cat {uuid.uuid4().hex[:8]}",
            "processing_priority": 9,
            "processing_interval_minutes": 120,
        }

        created = await async_client.post("/api/v1/categories", json=payload)
        assert created.status_code == 201
        data = created.json()
        assert data["processing_priority"] == 9
        assert data["processing_interval_minutes"] == 120

    async def test_list_categories(self, async_client) -> None:
        name1 = f"Cat 1 {uuid.uuid4().hex[:8]}"
        name2 = f"Cat 2 {uuid.uuid4().hex[:8]}"
        await async_client.post("/api/v1/categories", json={"name": name1})
        await async_client.post("/api/v1/categories", json={"name": name2})

        response = await async_client.get("/api/v1/categories")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2

    async def test_article_count_reflects_assignments(
        self, async_client, db_engine,
    ) -> None:
        category = await async_client.post(
            "/api/v1/categories",
            json={"name": f"Count Cat {uuid.uuid4().hex[:8]}"},
        )
        assert category.status_code == 201
        category_id = category.json()["id"]

        source = await async_client.post(
            "/api/v1/sources",
            json={"name": "Count Src", "url": unique_url("https://example.com/count")},
        )
        assert source.status_code == 201
        insert_article(db_engine, source.json()["id"], category_id)

        response = await async_client.get("/api/v1/categories")

        assert response.status_code == 200
        item = next(c for c in response.json() if c["id"] == category_id)
        assert item["article_count"] == 1

    async def test_category_search_filter_is_applied(self, async_client) -> None:
        name = f"Filtered Cat {uuid.uuid4().hex[:8]}"
        created = await async_client.post("/api/v1/categories", json={"name": name})
        assert created.status_code == 201

        response = await async_client.get(f"/api/v1/categories?search={name}")

        assert response.status_code == 200
        assert [item["name"] for item in response.json()] == [name]

    async def test_seed_categories(self, async_client) -> None:
        response = await async_client.post("/api/v1/categories/seed")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 9
        names = {c["name"] for c in data}
        assert "Politics" in names
        assert "Technology" in names


class TestPreferencesEndpoints:
    async def test_list_selected_categories(self, async_client) -> None:
        headers = {"X-User-ID": f"prefs-{uuid.uuid4().hex[:8]}"}
        created = await async_client.post(
            "/api/v1/categories",
            json={"name": f"Pref Cat {uuid.uuid4().hex[:8]}"},
        )
        assert created.status_code == 201
        category_id = created.json()["id"]

        draft = await async_client.post(
            "/api/v1/preferences",
            json={"category_id": category_id, "weight": 1.5},
            headers=headers,
        )
        assert draft.status_code == 201, draft.text

        try:
            listed = await async_client.get("/api/v1/preferences/categories", headers=headers)
            assert listed.status_code == 200, listed.text
            assert listed.json() == [category_id]
        finally:
            deleted = await async_client.delete(
                f"/api/v1/preferences/{category_id}", headers=headers,
            )
            assert deleted.status_code == 204, deleted.text


class TestAIEndpoints:
    async def test_provider_catalogue_excludes_ollama(self, async_client) -> None:
        response = await async_client.get("/api/v1/ai/providers")
        assert response.status_code == 200
        names = {item["name"] for item in response.json()["providers"]}
        assert "ollama" not in names

    async def test_ollama_endpoints_removed(self, async_client) -> None:
        response = await async_client.get("/api/v1/ai/test-ollama")
        assert response.status_code == 404


class TestAlertsEndpoints:
    async def test_list_alerts(self, async_client) -> None:
        response = await async_client.get("/api/v1/alerts")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_list_alerts_resolves_source_name(
        self, async_client, db_engine,
    ) -> None:
        source = await async_client.post(
            "/api/v1/sources",
            json={
                "name": f"Alert Src {uuid.uuid4().hex[:8]}",
                "url": unique_url("https://example.com/alert-src"),
            },
        )
        assert source.status_code == 201
        alert_id = insert_alert(db_engine, source.json()["id"])

        response = await async_client.get(
            f"/api/v1/alerts?source_id={source.json()['id']}",
        )

        assert response.status_code == 200
        item = next(a for a in response.json() if a["id"] == alert_id)
        assert item["source_name"] == source.json()["name"]

    async def test_alert_filters_are_applied(
        self, async_client, db_engine,
    ) -> None:
        source = await async_client.post(
            "/api/v1/sources",
            json={
                "name": f"Filter Src {uuid.uuid4().hex[:8]}",
                "url": unique_url("https://example.com/filter-src"),
            },
        )
        assert source.status_code == 201
        alert_id = insert_alert(db_engine, source.json()["id"])

        filtered = await async_client.get(
            f"/api/v1/alerts?source_id={source.json()['id']}&is_resolved=false",
        )
        resolved = await async_client.get(
            f"/api/v1/alerts?source_id={source.json()['id']}&is_resolved=true",
        )

        assert filtered.status_code == 200
        assert [item["id"] for item in filtered.json()] == [alert_id]
        assert resolved.status_code == 200
        assert resolved.json() == []

    async def test_unresolved_count(self, async_client) -> None:
        response = await async_client.get("/api/v1/alerts/stats/unresolved-count")
        assert response.status_code == 200
        data = response.json()
        assert "unresolved_count" in data
