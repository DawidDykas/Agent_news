from uuid import UUID

from app.db.models.source import SourceStatus, SourceType
from app.db.repositories.source import SourceRepository


class TestSourceRepository:
    def test_create_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(
            name="Test Source",
            url="https://example.com/rss",
            source_type=SourceType.RSS,
        )
        assert source.id is not None
        assert isinstance(source.id, UUID)
        assert source.name == "Test Source"
        assert source.url == "https://example.com/rss"
        assert source.source_type == SourceType.RSS
        assert source.status == SourceStatus.ACTIVE

    def test_get_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        created = repo.create(name="Test", url="https://example.com")
        fetched = repo.get(created.id)
        assert fetched is not None
        assert fetched.name == "Test"

    def test_get_nonexistent_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        result = repo.get("00000000-0000-0000-0000-000000000000")
        assert result is None

    def test_list_sources(self, db_session) -> None:
        repo = SourceRepository(db_session)
        repo.create(name="Source 1", url="https://example.com/1")
        repo.create(name="Source 2", url="https://example.com/2")
        repo.create(name="Source 3", url="https://example.com/3")

        items = repo.list(limit=10, offset=0)
        assert len(items) == 3

    def test_list_with_pagination(self, db_session) -> None:
        repo = SourceRepository(db_session)
        for i in range(5):
            repo.create(name=f"Source {i}", url=f"https://example.com/{i}")

        items, total = repo.paginate(offset=0, limit=2)
        assert len(items) == 2
        assert total == 5

        items2, _ = repo.paginate(offset=2, limit=2)
        assert len(items2) == 2

    def test_update_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(name="Original", url="https://example.com")
        updated = repo.update(source, name="Updated")
        assert updated.name == "Updated"

    def test_delete_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(name="To Delete", url="https://example.com")
        repo.delete(source)
        result = repo.get(source.id)
        assert result is None

    def test_increment_failure(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(name="Test", url="https://example.com")
        updated = repo.increment_failure(source.id, "Connection timeout")
        assert updated.consecutive_failures == 1
        assert updated.last_error == "Connection timeout"

    def test_record_success(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(name="Test", url="https://example.com")
        repo.increment_failure(source.id, "Error")
        updated = repo.record_success(source.id)
        assert updated.consecutive_failures == 0
        assert updated.last_error is None
        assert updated.last_success_at is not None

    def test_get_by_url(self, db_session) -> None:
        repo = SourceRepository(db_session)
        repo.create(name="Test", url="https://example.com/rss")
        found = repo.get_by(url="https://example.com/rss")
        assert found is not None
        assert found.url == "https://example.com/rss"

        not_found = repo.get_by(url="https://nonexistent.com")
        assert not_found is None
