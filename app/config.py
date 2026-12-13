"""Environment-backed application settings built with Pydantic."""

from functools import lru_cache

from pydantic import AliasChoices, Field, PostgresDsn, RedisDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection and connection-pool settings."""

    model_config = SettingsConfigDict(env_prefix="DATABASE__")

    host: str = "localhost"
    port: int = 5432
    user: str = "agent_news"
    password: SecretStr = "agent_news"
    name: str = "agent_news"
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600

    @property
    def url(self) -> PostgresDsn:
        """Build the synchronous SQLAlchemy URL.

        :returns: ``postgresql+psycopg`` DSN.
        :rtype: PostgresDsn
        """
        return PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            path=self.name,
        )

    @property
    def async_url(self) -> PostgresDsn:
        """Build the asynchronous SQLAlchemy URL.

        :returns: ``postgresql+asyncpg`` DSN.
        :rtype: PostgresDsn
        """
        return PostgresDsn.build(
            scheme="postgresql+asyncpg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            path=self.name,
        )


class RedisSettings(BaseSettings):
    """Redis connection settings."""

    model_config = SettingsConfigDict(env_prefix="REDIS__")

    host: str = "localhost"
    port: int = 6379
    password: SecretStr | None = None
    db: int = 0

    @property
    def url(self) -> RedisDsn:
        """Build the Redis DSN.

        :returns: Redis URL including credentials and database index.
        :rtype: RedisDsn
        """
        password_part = f":{self.password.get_secret_value()}@" if self.password else ""
        return RedisDsn.build(
            scheme="redis",
            username="",
            password=password_part.rstrip("@"),
            host=self.host,
            port=self.port,
            path=str(self.db),
        )


class CelerySettings(BaseSettings):
    """Celery broker, result backend and worker tuning."""

    model_config = SettingsConfigDict(env_prefix="CELERY__")

    broker_url: RedisDsn | None = None
    result_backend: RedisDsn | None = None
    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: list[str] = ["json"]
    timezone: str = "UTC"
    enable_utc: bool = True
    task_track_started: bool = True
    task_time_limit: int = 900
    task_soft_time_limit: int = 840
    worker_prefetch_multiplier: int = 4
    worker_max_tasks_per_child: int = 1000


class AISettings(BaseSettings):
    """Language-model provider, credentials and generation defaults."""

    model_config = SettingsConfigDict(env_prefix="AI__")

    default_provider: str = "openai"
    default_model: str = "gpt-4o"
    openai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("AI__OPENAI_API_KEY", "OPENAI_API_KEY"),
    )
    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("AI__ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
    )
    summary_language: str = "en"
    opencode_base_url: str = ""
    opencode_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("AI__OPENCODE_API_KEY", "OPENCODE_API_KEY"),
    )
    opencode_reasoning_effort: str = "low"
    request_timeout: int = 120
    max_tokens: int = 4000
    temperature: float = 0.2


class ScraperSettings(BaseSettings):
    """HTTP fetch defaults for RSS and HTML scrapers."""

    model_config = SettingsConfigDict(env_prefix="SCRAPER__")

    default_fetch_interval_minutes: int = 60
    request_timeout: int = 30
    max_concurrent_fetches: int = 10
    user_agent: str = "AgentNews/1.0 (+https://github.com/DawidDykas/Agent_news)"


class EmailSettings(BaseSettings):
    """SMTP settings used for scheduled reports."""

    model_config = SettingsConfigDict(env_prefix="EMAIL__")

    host: str = "localhost"
    port: int = 587
    username: str = ""
    password: SecretStr | None = None
    sender: str = "agent-news@localhost"
    use_tls: bool = True
    recipient: str = ""


DEFAULT_SECRET_KEY = "dev-secret-change-in-production"
PLACEHOLDER_SECRET_KEYS = frozenset(
    {
        DEFAULT_SECRET_KEY,
        "change-me-in-production",
        "change-me-session-signing-key",
    }
)


class SecuritySettings(BaseSettings):
    """Session cookie, password hashing and login-throttling settings.

    The group declares its own ``SECURITY__`` prefix so an ambient
    ``SECRET_KEY`` in the developer shell can never become the session
    signing key.
    """

    model_config = SettingsConfigDict(env_prefix="SECURITY__")

    secret_key: SecretStr = DEFAULT_SECRET_KEY
    session_ttl_days: int = 7
    cookie_name: str = "agent-news-session"
    cookie_secure: bool = False
    max_failed_logins: int = 5
    login_lockout_minutes: int = 5

    @property
    def uses_default_secret(self) -> bool:
        """Report whether the signing key is still the shipped dev default.

        :returns: ``True`` when the configured key is one of the placeholders
            shipped in ``.env.example`` or ``docker-compose.yml``.
        :rtype: bool
        """
        return self.secret_key.get_secret_value() in PLACEHOLDER_SECRET_KEYS


class ReportSettings(BaseSettings):
    """Report scheduling settings."""

    model_config = SettingsConfigDict(env_prefix="REPORT__")

    timezone: str = "Europe/Warsaw"


class Settings(BaseSettings):
    """Root application settings with nested configuration groups."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_nested_delimiter="__",
    )

    app_name: str = "Agent News"
    environment: str = "development"
    debug: bool = True
    secret_key: SecretStr = "dev-secret-change-in-production"
    log_level: str = "INFO"
    log_format: str = "json"

    security: SecuritySettings = SecuritySettings()
    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    celery: CelerySettings = CelerySettings()
    ai: AISettings = AISettings()
    scraper: ScraperSettings = ScraperSettings()
    email: EmailSettings = EmailSettings()
    report: ReportSettings = ReportSettings()

    smtp_host: str | None = Field(default=None, exclude=True)
    smtp_port: int | None = Field(default=None, exclude=True)
    smtp_user: str | None = Field(default=None, exclude=True)
    smtp_password: SecretStr | None = Field(default=None, exclude=True)
    smtp_from: str | None = Field(default=None, exclude=True)
    smtp_use_tls: bool | None = Field(default=None, exclude=True)
    smtp_to: str | None = Field(default=None, exclude=True)

    @model_validator(mode="after")
    def _apply_smtp_settings(self) -> "Settings":
        """Apply flat ``SMTP_*`` overrides to the nested email settings.

        :returns: The mutated settings instance.
        :rtype: Settings
        """
        if self.smtp_host:
            self.email.host = self.smtp_host
        if self.smtp_port:
            self.email.port = self.smtp_port
        if self.smtp_user:
            self.email.username = self.smtp_user
        if self.smtp_password:
            self.email.password = self.smtp_password
        if self.smtp_from:
            self.email.sender = self.smtp_from
        if self.smtp_use_tls is not None:
            self.email.use_tls = self.smtp_use_tls
        if self.smtp_to:
            self.email.recipient = self.smtp_to
        return self

    @property
    def database_url(self) -> PostgresDsn:
        """Return the synchronous database URL.

        :returns: ``postgresql+psycopg`` DSN.
        :rtype: PostgresDsn
        """
        return self.database.url

    @property
    def redis_url(self) -> RedisDsn:
        """Return the Redis URL.

        :returns: Redis DSN.
        :rtype: RedisDsn
        """
        return self.redis.url

    @property
    def celery_broker_url(self) -> RedisDsn:
        """Return the configured broker URL or fall back to Redis.

        :returns: Celery broker URL.
        :rtype: RedisDsn
        """
        if self.celery.broker_url:
            return self.celery.broker_url
        return self.redis.url

    @property
    def celery_result_backend(self) -> RedisDsn:
        """Return the configured result backend or fall back to Redis.

        :returns: Celery result backend URL.
        :rtype: RedisDsn
        """
        if self.celery.result_backend:
            return self.celery.result_backend
        return self.redis.url


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached settings instance.

    :returns: Application settings.
    :rtype: Settings
    """
    return Settings()
