"""Settings tests guarding against generic environment variables leaking in."""

from app.config import AISettings, DatabaseSettings, EmailSettings, RedisSettings


def test_database_settings_ignore_generic_env_vars(monkeypatch) -> None:
    monkeypatch.setenv("USER", "someone-else")
    monkeypatch.setenv("PASSWORD", "bogus")
    monkeypatch.setenv("HOST", "bogus-host")
    monkeypatch.setenv("PORT", "12345")

    settings = DatabaseSettings()

    assert settings.user == "agent_news"
    assert settings.password.get_secret_value() == "agent_news"
    assert settings.host == "localhost"
    assert settings.port == 5432


def test_database_settings_read_prefixed_env_vars(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE__USER", "custom-user")

    assert DatabaseSettings().user == "custom-user"


def test_redis_and_email_settings_ignore_generic_env_vars(monkeypatch) -> None:
    monkeypatch.setenv("USERNAME", "someone-else")
    monkeypatch.setenv("PASSWORD", "bogus")
    monkeypatch.setenv("DB", "9")

    redis = RedisSettings()
    email = EmailSettings()

    assert redis.host == "localhost"
    assert redis.port == 6379
    assert redis.db == 0
    assert redis.password is None
    assert email.username == ""
    assert email.password is None
    assert email.port == 587


def test_redis_and_email_settings_read_prefixed_env_vars(monkeypatch) -> None:
    monkeypatch.setenv("REDIS__HOST", "redis-cache")
    monkeypatch.setenv("EMAIL__PORT", "2525")

    assert RedisSettings().host == "redis-cache"
    assert EmailSettings().port == 2525


def test_ai_settings_prefer_prefixed_api_keys(monkeypatch) -> None:
    monkeypatch.setenv("AI__OPENAI_API_KEY", "sk-prefixed")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-flat")

    assert AISettings().openai_api_key.get_secret_value() == "sk-prefixed"


def test_ai_settings_accept_flat_api_key_fallback(monkeypatch) -> None:
    monkeypatch.delenv("AI__OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-flat")

    assert AISettings().openai_api_key.get_secret_value() == "sk-flat"
