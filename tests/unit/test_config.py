"""Settings tests guarding against generic environment variables leaking in.

Some dependencies (crawl4ai) call ``load_dotenv`` on import, so ``.env`` values
can appear in ``os.environ`` mid-suite. Every test clears the prefixed keys it
asserts on to stay independent of ambient state.
"""

import pytest

from app.config import (
    DEFAULT_SECRET_KEY,
    AISettings,
    DatabaseSettings,
    EmailSettings,
    RedisSettings,
    SecuritySettings,
)

DATABASE_KEYS = (
    "DATABASE__HOST",
    "DATABASE__PORT",
    "DATABASE__USER",
    "DATABASE__PASSWORD",
    "DATABASE__NAME",
)
REDIS_KEYS = ("REDIS__HOST", "REDIS__PORT", "REDIS__DB", "REDIS__PASSWORD")
EMAIL_KEYS = (
    "EMAIL__HOST",
    "EMAIL__PORT",
    "EMAIL__USERNAME",
    "EMAIL__PASSWORD",
    "EMAIL__USE_TLS",
    "EMAIL__SENDER",
    "EMAIL__RECIPIENT",
)
AI_KEY_KEYS = ("AI__OPENAI_API_KEY", "OPENAI_API_KEY")
SECURITY_KEYS = (
    "SECURITY__SECRET_KEY",
    "SECURITY__SESSION_TTL_DAYS",
    "SECURITY__COOKIE_NAME",
    "SECURITY__COOKIE_SECURE",
    "SECURITY__MAX_FAILED_LOGINS",
    "SECURITY__LOGIN_LOCKOUT_MINUTES",
)


@pytest.fixture
def clean_env(monkeypatch):
    for key in DATABASE_KEYS + REDIS_KEYS + EMAIL_KEYS + AI_KEY_KEYS + SECURITY_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_database_settings_ignore_generic_env_vars(clean_env) -> None:
    clean_env.setenv("USER", "someone-else")
    clean_env.setenv("PASSWORD", "bogus")
    clean_env.setenv("HOST", "bogus-host")
    clean_env.setenv("PORT", "12345")

    settings = DatabaseSettings()

    assert settings.user == "agent_news"
    assert settings.password.get_secret_value() == "agent_news"
    assert settings.host == "localhost"
    assert settings.port == 5432


def test_database_settings_read_prefixed_env_vars(clean_env) -> None:
    clean_env.setenv("DATABASE__USER", "custom-user")

    assert DatabaseSettings().user == "custom-user"


def test_redis_and_email_settings_ignore_generic_env_vars(clean_env) -> None:
    clean_env.setenv("USERNAME", "someone-else")
    clean_env.setenv("PASSWORD", "bogus")
    clean_env.setenv("DB", "9")

    redis = RedisSettings()
    email = EmailSettings()

    assert redis.host == "localhost"
    assert redis.port == 6379
    assert redis.db == 0
    assert redis.password is None
    assert email.username == ""
    assert email.password is None
    assert email.port == 587


def test_redis_and_email_settings_read_prefixed_env_vars(clean_env) -> None:
    clean_env.setenv("REDIS__HOST", "redis-cache")
    clean_env.setenv("EMAIL__PORT", "2525")

    assert RedisSettings().host == "redis-cache"
    assert EmailSettings().port == 2525


def test_ai_settings_prefer_prefixed_api_keys(clean_env) -> None:
    clean_env.setenv("AI__OPENAI_API_KEY", "sk-prefixed")
    clean_env.setenv("OPENAI_API_KEY", "sk-flat")

    assert AISettings().openai_api_key.get_secret_value() == "sk-prefixed"


def test_ai_settings_accept_flat_api_key_fallback(clean_env) -> None:
    clean_env.setenv("OPENAI_API_KEY", "sk-flat")

    assert AISettings().openai_api_key.get_secret_value() == "sk-flat"


def test_security_settings_ignore_the_ambient_secret_key(clean_env) -> None:
    clean_env.setenv("SECRET_KEY", "shell-value")
    clean_env.setenv("COOKIE_NAME", "someone-else")

    settings = SecuritySettings()

    assert settings.secret_key.get_secret_value() == DEFAULT_SECRET_KEY
    assert settings.cookie_name == "agent-news-session"
    assert settings.uses_default_secret is True


def test_security_settings_read_the_prefixed_key(clean_env) -> None:
    clean_env.setenv("SECURITY__SECRET_KEY", "a" * 64)
    clean_env.setenv("SECURITY__SESSION_TTL_DAYS", "2")

    settings = SecuritySettings()

    assert settings.secret_key.get_secret_value() == "a" * 64
    assert settings.session_ttl_days == 2
    assert settings.uses_default_secret is False
