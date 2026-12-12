"""Retry policy for the article-processing task.

Celery reads ``autoretry_for`` / ``dont_autoretry_for`` from the task when an
exception escapes, so assert the declaration: a missing API key is permanent
for the current configuration and retrying it four times per article is what
turned one broken provider into 127 alerts.
"""

from app.ai.providers import ProviderNotConfiguredError
from app.workers.tasks import ai


def test_missing_credentials_are_excluded_from_retries() -> None:
    assert ProviderNotConfiguredError in ai.process_article.dont_autoretry_for


def test_unexpected_errors_still_retry() -> None:
    assert Exception in ai.process_article.autoretry_for
    assert ai.process_article.retry_kwargs["max_retries"] == 3


def test_provider_raises_the_dedicated_error(monkeypatch) -> None:
    from app.ai import providers

    monkeypatch.setattr(providers, "get_settings", lambda: _empty_settings())

    try:
        providers.LLMProviderFactory.create(providers.LLMProvider.OPENAI, "gpt-4o")
    except ProviderNotConfiguredError as error:
        assert "API key not configured" in str(error)
    else:
        raise AssertionError("a missing key must raise ProviderNotConfiguredError")


def _empty_settings():
    class _AI:
        openai_api_key = None
        anthropic_api_key = None
        opencode_api_key = None

    class _Settings:
        ai = _AI()

    return _Settings()
