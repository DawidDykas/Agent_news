"""Integration tests for article processing and the unprocessed queue."""

import asyncio
import uuid

from sqlalchemy import delete, select, update

from app.db.models import Article, ArticleCategory, Category, Summary, UserPreference
from app.workers.tasks import ai as ai_tasks
from tests.integration.worker_test_support import article_url, now


class TestArticleProcessing:
    def test_non_preferred_category_is_skipped_without_force(
        self, session, session_factory, source, summarize_calls, monkeypatch,
    ) -> None:
        marker = uuid.uuid4().hex[:8]
        preferred = Category(name=f"worker-test-preferred-{marker}")
        assigned = Category(name=f"worker-test-assigned-{marker}")
        session.add_all([preferred, assigned])
        session.flush()
        session.add(
            UserPreference(
                user_id=f"worker-test-{marker}",
                category_id=str(preferred.id),
                weight=1.0,
            ),
        )
        article = Article(
            source_id=str(source.id),
            title="Filtered article",
            url=article_url(),
            content="body",
            fetched_at=now(),
            ai_classified_at=now(),
        )
        session.add(article)
        session.flush()
        session.add(
            ArticleCategory(
                article_id=str(article.id),
                category_id=str(assigned.id),
                assigned_by="test",
            ),
        )
        session.commit()

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)

        article_id = str(article.id)
        result = asyncio.run(ai_tasks._process_article_async(article_id))

        assert result["status"] == "skipped"
        assert result["reason"] == "not_in_preferences"
        assert summarize_calls == []

        forced = asyncio.run(ai_tasks._process_article_async(article_id, force=True))
        assert forced["status"] == "success"
        assert len(summarize_calls) == 1

        session.expire_all()
        assert session.get(Article, article_id).summary == "Generated"

        session.execute(delete(Summary).where(Summary.article_id == article_id))
        session.execute(delete(ArticleCategory).where(ArticleCategory.article_id == article_id))
        session.execute(delete(Article).where(Article.id == article_id))
        session.execute(delete(UserPreference).where(UserPreference.user_id == f"worker-test-{marker}"))
        session.execute(delete(Category).where(Category.id.in_([str(preferred.id), str(assigned.id)])))
        session.commit()

    def test_same_category_is_processed_without_force(
        self, session, session_factory, source, summarize_calls, monkeypatch,
    ) -> None:
        marker = uuid.uuid4().hex[:8]
        preferred = Category(name=f"worker-test-match-{marker}")
        session.add(preferred)
        session.flush()
        session.add(
            UserPreference(
                user_id=f"worker-test-{marker}",
                category_id=str(preferred.id),
                weight=1.0,
            ),
        )
        article = Article(
            source_id=str(source.id),
            title="Preferred article",
            url=article_url(),
            content="body",
            fetched_at=now(),
            ai_classified_at=now(),
        )
        session.add(article)
        session.flush()
        session.add(
            ArticleCategory(
                article_id=str(article.id),
                category_id=str(preferred.id),
                assigned_by="test",
            ),
        )
        session.commit()

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)

        result = asyncio.run(ai_tasks._process_article_async(str(article.id)))

        assert result["status"] == "success"
        assert len(summarize_calls) == 1

    def test_unprocessed_queue_ignores_preferences_when_none_exist(
        self, session, session_factory, source, monkeypatch,
    ) -> None:
        saved = [
            {
                "user_id": pref.user_id,
                "category_id": pref.category_id,
                "weight": pref.weight,
                "created_at": pref.created_at,
                "updated_at": pref.updated_at,
            }
            for pref in session.execute(select(UserPreference)).scalars().all()
        ]
        session.execute(delete(UserPreference))
        article = Article(
            source_id=str(source.id),
            title="Queued without preferences",
            url=article_url(),
            fetched_at=now(),
            ai_classified_at=now(),
        )
        session.add(article)
        session.commit()

        queued: list[str] = []

        class FakeTask:
            def apply_async(self, args, priority=0) -> None:
                queued.append(args[0])

        class FakeLock:
            def delete(self, key: str) -> None:
                return None

        async def fake_classify(limit: int) -> int:
            return 0

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)
        monkeypatch.setattr(ai_tasks, "process_article", FakeTask())
        monkeypatch.setattr(ai_tasks, "_classification_lock", lambda: (FakeLock(), "k", True))
        monkeypatch.setattr(ai_tasks, "_classify_pending_titles", fake_classify)

        try:
            result = ai_tasks.process_unprocessed_articles(limit=1000)
        finally:
            session.add_all(UserPreference(**row) for row in saved)
            session.commit()

        assert result["status"] == "completed"
        assert result["articles_queued"] >= 1
        assert str(article.id) in queued


class TestUnprocessedQueue:
    def test_queue_skips_categories_outside_preferences(
        self, session, session_factory, source, monkeypatch,
    ) -> None:
        marker = uuid.uuid4().hex[:8]
        preferred = Category(name=f"queue-pref-{marker}")
        other = Category(name=f"queue-other-{marker}")
        session.add_all([preferred, other])
        session.flush()
        session.add(UserPreference(
            user_id=f"queue-user-{marker}",
            category_id=str(preferred.id),
            weight=5,
        ))
        preferred_article = Article(
            source_id=str(source.id),
            title=f"Inside preferences {marker}",
            url=article_url(),
            content="body",
            fetched_at=now(),
            ai_classified_at=now(),
        )
        other_article = Article(
            source_id=str(source.id),
            title=f"Outside preferences {marker}",
            url=article_url(),
            content="body",
            fetched_at=now(),
            ai_classified_at=now(),
        )
        session.add_all([preferred_article, other_article])
        session.flush()
        session.add_all([
            ArticleCategory(
                article_id=str(preferred_article.id),
                category_id=str(preferred.id),
                assigned_by="test",
            ),
            ArticleCategory(
                article_id=str(other_article.id),
                category_id=str(other.id),
                assigned_by="test",
            ),
        ])
        session.commit()
        preferred_id = str(preferred_article.id)
        other_id = str(other_article.id)

        queued: list[str] = []

        class FakeTask:
            def apply_async(self, args, priority=0) -> None:
                queued.append(args[0])

        class FakeLock:
            def delete(self, key: str) -> None:
                return None

        async def fake_classify(limit: int) -> int:
            return 0

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)
        monkeypatch.setattr(ai_tasks, "process_article", FakeTask())
        monkeypatch.setattr(ai_tasks, "_classification_lock", lambda: (FakeLock(), "k", True))
        monkeypatch.setattr(ai_tasks, "_classify_pending_titles", fake_classify)

        try:
            result = ai_tasks.process_unprocessed_articles(limit=1000)
        finally:
            session.execute(delete(ArticleCategory).where(ArticleCategory.article_id.in_([preferred_id, other_id])))
            session.execute(delete(Article).where(Article.id.in_([preferred_id, other_id])))
            session.execute(delete(UserPreference).where(UserPreference.user_id == f"queue-user-{marker}"))
            session.execute(delete(Category).where(Category.id.in_([str(preferred.id), str(other.id)])))
            session.commit()

        assert result["status"] == "completed"
        assert preferred_id in queued
        assert other_id not in queued


class TestBatchClassification:
    def test_titles_are_classified_in_batches(
        self, session, session_factory, source, monkeypatch,
    ) -> None:
        marker = uuid.uuid4().hex[:8]
        category = Category(name=f"batch-category-{marker}")
        session.add(category)
        session.flush()

        stale_ids = session.execute(
            select(Article.id).where(Article.ai_classified_at.is_(None)),
        ).scalars().all()
        if stale_ids:
            session.execute(
                update(Article)
                .where(Article.id.in_(stale_ids))
                .values(ai_classified_at=now()),
            )

        articles = [
            Article(
                source_id=str(source.id),
                title=f"Batch title {marker} {index}",
                url=article_url(),
                content="body",
                fetched_at=now(),
            )
            for index in range(3)
        ]
        session.add_all(articles)
        session.commit()
        article_ids = [str(article.id) for article in articles]

        calls: list[int] = []

        async def fake_batch(titles, categories, provider=None, model=None):
            calls.append(len(titles))
            return {
                index: [{"name": category.name, "confidence": 0.9}]
                for index in range(1, len(titles) + 1)
            }

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)
        monkeypatch.setattr(ai_tasks, "CLASSIFICATION_BATCH_SIZE", 2)
        monkeypatch.setattr(ai_tasks, "classify_articles_batch", fake_batch)

        try:
            classified = asyncio.run(ai_tasks._classify_pending_titles(limit=3))
        finally:
            session.execute(delete(ArticleCategory).where(ArticleCategory.article_id.in_(article_ids)))
            session.execute(delete(Article).where(Article.id.in_(article_ids)))
            session.execute(delete(Category).where(Category.id == str(category.id)))
            if stale_ids:
                session.execute(
                    update(Article)
                    .where(Article.id.in_(stale_ids))
                    .values(ai_classified_at=None),
                )
            session.commit()
            session.expire_all()

        assert classified == 3
        assert calls == [2, 1]
        assert session.execute(
            select(ArticleCategory).where(ArticleCategory.article_id.in_(article_ids)),
        ).scalars().all() == []
