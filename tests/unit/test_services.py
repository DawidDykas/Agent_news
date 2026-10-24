import pytest

from app.core.exceptions import ConflictError, NotFoundError
from app.db.models.source import SourceType
from app.schemas.source import SourceCreate, SourceUpdate
from app.services.source_service import SourceService


class TestSourceService:
    def test_create_source(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Test", url="https://example.com/rss", source_type=SourceType.RSS)
        result = service.create_source(data)
        assert result.name == "Test"
        assert str(result.url) == "https://example.com/rss"
        assert result.source_type == SourceType.RSS

    def test_create_duplicate_source_raises_conflict(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Test", url="https://example.com/rss")
        service.create_source(data)

        with pytest.raises(ConflictError):
            service.create_source(data)

    def test_get_source(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Test", url="https://example.com/rss")
        created = service.create_source(data)
        fetched = service.get_source(created.id)
        assert fetched.id == created.id

    def test_get_nonexistent_source_raises_not_found(self, db_session) -> None:
        service = SourceService(db_session)
        with pytest.raises(NotFoundError):
            service.get_source("00000000-0000-0000-0000-000000000000")

    def test_update_source(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Original", url="https://example.com/rss")
        created = service.create_source(data)
        updated = service.update_source(created.id, SourceUpdate(name="Updated"))
        assert updated.name == "Updated"

    def test_delete_source(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Test", url="https://example.com/rss")
        created = service.create_source(data)
        service.delete_source(created.id)
        with pytest.raises(NotFoundError):
            service.get_source(created.id)

    def test_toggle_source(self, db_session) -> None:
        service = SourceService(db_session)
        data = SourceCreate(name="Test", url="https://example.com/rss")
        created = service.create_source(data)
        assert created.status.value == "active"

        toggled = service.toggle_source(created.id)
        assert toggled.status.value == "inactive"

        toggled2 = service.toggle_source(created.id)
        assert toggled2.status.value == "active"

    def test_list_sources_pagination(self, db_session) -> None:
        service = SourceService(db_session)
        for i in range(5):
            service.create_source(SourceCreate(name=f"Source {i}", url=f"https://example.com/{i}"))

        page = service.list_sources(limit=2, offset=0)
        assert len(page.items) == 2
        assert page.total == 5
        assert page.has_next is True
        assert page.has_prev is False

        page2 = service.list_sources(limit=2, offset=2)
        assert len(page2.items) == 2
        assert page2.has_prev is True
