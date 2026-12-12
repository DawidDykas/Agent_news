"""Integration tests for article processing and the unprocessed queue."""

import asyncio
import uuid

import pytest
from sqlalchemy import delete, select

from app.db.models import Article, ArticleCategory, Category, UserPreference
from app.workers.tasks import ai as ai_tasks
from tests.integration.worker_test_support import article_url, now


class TestArticleProcessing:
    def test_force_bypasses_preference_filter(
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

        skipped = asyncio.run(ai_tasks._process_article_async(str(article.id)))
        assert skipped["status"] == "skipped"
        assert skipped["reason"] == "not_in_preferences"
        assert summarize_calls == []

        forced = asyncio.run(ai_tasks._process_article_async(str(article.id), force=True))
        assert forced["status"] == "success"
        assert len(summarize_calls) == 1

        session.expire_all()
        assert session.get(Article, article.id).summary == "Generated"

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
            result = ai_tasks.process_unprocessed_articles(limit=50)
        finally:
            session.add_all(UserPreference(**row) for row in saved)
            session.commit()

        assert result["status"] == "completed"
        assert result["articles_queued"] >= 1
        assert str(article.id) in queued
