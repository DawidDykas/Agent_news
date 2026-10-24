import uuid

import pytest

from app.core.exceptions import ConflictError, NotFoundError
from app.db.models.source import SourceType
from app.schemas.source import SourceCreate, SourceUpdate
from app.services.source_service import SourceService


def unique_url(base: str) -> str:
    return f"{base}?test={uuid.uuid4().hex[:8]}"


class TestSourceService:
    def test_create_source(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Test", url=url, source_type=SourceType.RSS)
        result = service.create_source(data)
        assert result.name == "Test"
        assert str(result.url).startswith("https://example.com/rss")
        assert result.source_type == SourceType.RSS

    def test_create_duplicate_source_raises_conflict(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Test", url=url)
        service.create_source(data)

        with pytest.raises(ConflictError):
            service.create_source(data)

    def test_get_source(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Test", url=url)
        created = service.create_source(data)
        fetched = service.get_source(created.id)
        assert fetched.id == created.id

    def test_get_nonexistent_source_raises_not_found(self, db_session) -> None:
        service = SourceService(db_session)
        with pytest.raises(NotFoundError):
            service.get_source("00000000-0000-0000-0000-000000000000")

    def test_update_source(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Original", url=url)
        created = service.create_source(data)
        updated = service.update_source(created.id, SourceUpdate(name="Updated"))
        assert updated.name == "Updated"

    def test_delete_source(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Test", url=url)
        created = service.create_source(data)
        service.delete_source(created.id)
        with pytest.raises(NotFoundError):
            service.get_source(created.id)

    def test_toggle_source(self, db_session) -> None:
        service = SourceService(db_session)
        url = unique_url("https://example.com/rss")
        data = SourceCreate(name="Test", url=url)
        created = service.create_source(data)
        assert created.status.value == "active"

        toggled = service.toggle_source(created.id)
        assert toggled.status.value == "inactive"

        toggled2 = service.toggle_source(created.id)
        assert toggled2.status.value == "active"

    def test_list_sources_pagination(self, db_session) -> None:
        service = SourceService(db_session)
        urls = [unique_url(f"https://example.com/{i}") for i in range(5)]
        for i, url in enumerate(urls):
            service.create_source(SourceCreate(name=f"Source {i}", url=url))

        # Use a large limit to get all test items in one page
        page = service.list_sources(limit=100, offset=0)
        # Filter to only our test sources
        test_items = [item for item in page.items if item.url in urls]
        assert len(test_items) == 5
        assert page.has_prev is False
