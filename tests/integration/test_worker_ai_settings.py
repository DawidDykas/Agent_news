"""Integration tests for summary regeneration settings."""

import asyncio

from sqlalchemy import delete, select

from app.db.models import AppSetting, Article
from app.workers.tasks import ai as ai_tasks
from tests.integration.worker_test_support import article_url, now

SETTING_KEYS = ("ai.default_provider", "ai.default_model", "ai.summary_language")


class TestRegenerateSummarySettings:
    def test_uses_saved_app_settings(
        self, session, session_factory, source, summarize_calls, monkeypatch,
    ) -> None:
        saved = [
            {"key": row.key, "value": row.value}
            for row in session.execute(
                select(AppSetting).where(AppSetting.key.in_(SETTING_KEYS)),
            ).scalars().all()
        ]
        session.execute(delete(AppSetting).where(AppSetting.key.in_(SETTING_KEYS)))
        session.add_all(
            [
                AppSetting(key="ai.default_provider", value="opencode"),
                AppSetting(key="ai.default_model", value="kimi-k3.1-pro"),
                AppSetting(key="ai.summary_language", value="pl"),
            ],
        )
        article = Article(
            source_id=str(source.id),
            title="Regenerate me",
            url=article_url(),
            content="body",
            fetched_at=now(),
        )
        session.add(article)
        session.commit()

        monkeypatch.setattr(ai_tasks, "SessionLocal", session_factory)

        try:
            result = asyncio.run(ai_tasks._regenerate_summary_async(str(article.id)))
        finally:
            session.execute(delete(AppSetting).where(AppSetting.key.in_(SETTING_KEYS)))
            session.add_all(AppSetting(**row) for row in saved)
            session.commit()

        assert result["status"] == "success"
        assert summarize_calls[0]["provider"] == "opencode"
        assert summarize_calls[0]["model"] == "kimi-k3.1-pro"
        assert summarize_calls[0]["language"] == "pl"
