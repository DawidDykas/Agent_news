import uuid
from uuid import UUID

from app.db.models.category import Category
from app.db.models.source import SourceStatus, SourceType
from app.db.repositories.preference import UserPreferenceRepository
from app.db.repositories.source import SourceRepository


def unique_url(base: str) -> str:
    return f"{base}?test={uuid.uuid4().hex[:8]}"


class TestUserPreferenceRepository:
    def test_count_by_user(self, db_session) -> None:
        repo = UserPreferenceRepository(db_session)
        user_id = f"prefs-{uuid.uuid4().hex[:8]}"
        for _ in range(2):
            category = Category(name=f"Pref {uuid.uuid4().hex[:8]}")
            db_session.add(category)
            db_session.flush()
            repo.create(user_id=user_id, category_id=category.id, weight=1.0)

        assert repo.count_by_user(user_id) == 2
        assert repo.count_by_user(f"other-{user_id}") == 0

    def test_paginate_by_user(self, db_session) -> None:
        repo = UserPreferenceRepository(db_session)
        user_id = f"prefs-{uuid.uuid4().hex[:8]}"
        weights = [0.5, 2.5, 1.0]
        for weight in weights:
            category = Category(name=f"Pref {uuid.uuid4().hex[:8]}")
            db_session.add(category)
            db_session.flush()
            repo.create(user_id=user_id, category_id=category.id, weight=weight)

        items, total = repo.paginate_by_user(user_id, offset=0, limit=2)

        assert total == 3
        assert [item.weight for item in items] == [2.5, 1.0]


class TestSourceRepository:
    def test_create_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        source = repo.create(
            name="Test Source",
            url=unique_url("https://example.com/rss"),
            source_type=SourceType.RSS,
        )
        assert source.id is not None
        assert isinstance(source.id, UUID)
        assert source.name == "Test Source"
        assert source.url.startswith("https://example.com/rss")
        assert source.source_type == SourceType.RSS
        assert source.status == SourceStatus.ACTIVE

    def test_get_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com")
        created = repo.create(name="Test", url=url)
        fetched = repo.get(created.id)
        assert fetched is not None
        assert fetched.name == "Test"

    def test_get_nonexistent_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        result = repo.get("00000000-0000-0000-0000-000000000000")
        assert result is None

    def test_list_sources(self, db_session) -> None:
        repo = SourceRepository(db_session)
        urls = [unique_url(f"https://example.com/{i}") for i in range(3)]
        for i, url in enumerate(urls):
            repo.create(name=f"Source {i}", url=url)

        # Use a large limit to ensure we get all test sources
        items = repo.list(limit=100, offset=0)
        # Filter to only our test sources
        test_items = [item for item in items if item.url in urls]
        assert len(test_items) == 3

    def test_list_with_pagination(self, db_session) -> None:
        repo = SourceRepository(db_session)
        urls = [unique_url(f"https://example.com/{i}") for i in range(5)]
        for i, url in enumerate(urls):
            repo.create(name=f"Source {i}", url=url)

        # Use a large limit to get all test items in one page
        items, total = repo.paginate(offset=0, limit=100)
        # Filter to only our test sources
        test_items = [item for item in items if item.url in urls]
        assert len(test_items) == 5

    def test_update_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com")
        source = repo.create(name="Original", url=url)
        updated = repo.update(source, name="Updated")
        assert updated.name == "Updated"

    def test_delete_source(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com")
        source = repo.create(name="To Delete", url=url)
        repo.delete(source)
        result = repo.get(source.id)
        assert result is None

    def test_increment_failure(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com")
        source = repo.create(name="Test", url=url)
        updated = repo.increment_failure(source.id, "Connection timeout")
        assert updated.consecutive_failures == 1
        assert updated.last_error == "Connection timeout"

    def test_record_success(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com")
        source = repo.create(name="Test", url=url)
        repo.increment_failure(source.id, "Error")
        updated = repo.record_success(source.id)
        assert updated.consecutive_failures == 0
        assert updated.last_error is None
        assert updated.last_success_at is not None

    def test_get_by_url(self, db_session) -> None:
        repo = SourceRepository(db_session)
        url = unique_url("https://example.com/rss")
        repo.create(name="Test", url=url)
        found = repo.get_by(url=url)
        assert found is not None
        assert found.url == url

        not_found = repo.get_by(url=unique_url("https://nonexistent.com"))
        assert not_found is None
