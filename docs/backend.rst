Backend documentation
=====================

This page describes the server-side architecture, request lifecycle, background
jobs and operational constraints. The generated API reference for every module
is available in :doc:`autoapi/index`.

Runtime stack
-------------

- FastAPI application created by ``app.main.create_app`` and served as
  ``app.main:app``.
- SQLAlchemy 2.0 in synchronous mode with the ``psycopg`` driver.
- PostgreSQL 16 with the ``pgvector`` image; no vector columns are used.
- Alembic migrations, applied by ``docker-entrypoint.sh`` before the API starts.
- Celery with Redis as broker and result backend.
- LangChain chat models for OpenAI, Anthropic and OpenCode.

Application factory and middleware
----------------------------------

``create_app`` performs the following steps:

1. Loads ``Settings`` through ``get_settings``.
2. Registers the CORS middleware (outermost) and ``CSRFMiddleware``.
3. Mounts ``/static`` from ``app/static``.
4. Registers exception handlers that translate ``AppException`` subclasses into
   JSON responses.
5. Copies every router under ``/api/v1`` and mounts the UI router at the root.

The session signing key must not stay on one of the shipped placeholders
(``.env.example``, ``docker-compose.yml``): with ``DEBUG=false`` the lifespan
raises ``InsecureSessionKeyError`` instead of starting, and ``DEBUG=true`` only
logs a warning.

CSRF protection applies to unsafe requests outside ``/api/v1``. The token is
issued as an ``agent-news-csrf`` cookie, rendered into a ``meta`` tag and echoed
back through the ``X-CSRF-Token`` header by HTMX and ``fetch`` calls.

Package map
-----------

``app/api``
    REST routers (``/api/v1``), dependencies, error handlers and the
    server-rendered UI routes with their HTMX partials.

``app/ai``
    Provider factory, title classifier, summarizer, prompts and the
    ``LLMProvider`` enum.

``app/core``
    Domain exceptions and pagination primitives.

``app/db``
    Engine and session factory, ORM models, repositories and the Alembic
    metadata base.

``app/schemas``
    Pydantic request and response models.

``app/scrapers``
    RSS/Atom and HTML scrapers plus the source-type registry.

``app/services``
    Business logic for sources, categories, articles, preferences and alerts.

``app/ui``
    Jinja environment, CSRF middleware, translation catalogue and locales.

``app/workers``
    Celery application and the fetch, AI and health tasks.

``app/utils``
    Ad-hoc helpers that are not part of the request path.

Database layer
--------------

The schema contains the following tables:

``sources``
    Configured feeds or pages with health counters and fetch settings.

``articles``
    Fetched articles; ``url`` is globally unique. ``fetched_at`` has no database
    default and must be supplied by writers.

``categories``
    Topic taxonomy used for classification and preferences.

``article_categories``
    Many-to-many join table with primary key ``(article_id, category_id)``.

``summaries``
    Per-article AI output. There is no unique constraint on ``article_id``.

``category_summaries``
    Per-category and aggregate summaries. The aggregate row stores a ``NULL``
    category, which PostgreSQL unique constraints do not cover.

``user_preferences``
    Category weights per ``user_id``; unique on ``(user_id, category_id)``.

``alerts``
    Fetch, parsing and processing failures with severity and resolution state.

``processing_logs``
    Audit model that exists in the schema but is not written by the current
    pipeline.

``app_settings``
    Key/value store for runtime settings edited from the UI.

``report_schedules``
    Recipient, period and interval for scheduled e-mail reports.

``app.db.session`` creates one global engine (pool size 10, overflow 20,
``pool_pre_ping``, UTC on connect) and ``SessionLocal`` with
``expire_on_commit=False``. ``get_db`` commits after every request, including
reads. Workers open ``SessionLocal`` directly and close it in ``finally``.

Migrations are authoritative. ``init_db`` and ``drop_db`` exist for local
experiments only.

Request lifecycle
-----------------

- API endpoints are synchronous functions and run in the threadpool.
- UI endpoints are ``async`` but execute blocking SQLAlchemy calls, so long
  queries block the event loop.
- Repositories and services share the request session; services commit
  explicitly where a write must be durable before returning.
- Pagination uses ``app.core.pagination.Page`` and ``PageParams``.

AI pipeline
-----------

``fetch_source``
    Upserts articles by URL and updates source health.

``process_unprocessed_articles``
    Classifies article titles only, writes ``article_categories`` and
    ``articles.ai_classified_at``, then keeps articles whose categories
    intersect the union of all users' preferences.

``process_article``
    Summarizes one article and writes both ``articles.summary`` and a
    ``summaries`` row. Redis locks prevent duplicate work.

``generate_category_summaries``
    Builds per-category summaries for ``24h`` and ``7d`` plus the aggregate row.

``send_due_reports``
    Queues summary generation and e-mail delivery for due report schedules.

Redis locks use a 1800 second TTL for article processing, title classification
and category-summary generation.

Configuration
-------------

Settings come from two places:

- ``app.config.Settings`` reads environment variables and ``.env`` using the
  ``__`` nested delimiter.
- The ``app_settings`` table stores values edited in the UI.

Workers read ``ai.default_provider``, ``ai.default_model``,
``ai.summary_language``, ``email.*`` and ``summary.schedule.*`` from the
database. Provider base URLs and API keys come only from environment settings.

Background jobs
---------------

Celery routes tasks to four queues: ``default``, ``fetch``, ``ai`` and
``reports``. The beat schedule contains:

- ``health-ping-every-minute``
- ``fetch-due-sources-every-5-minutes``
- ``process-unprocessed-articles-every-10-minutes`` (configured at 60 seconds)
- ``generate-scheduled-summaries-every-minute``
- ``category-summaries-every-day``
- ``send-due-reports-every-minute``

Error handling and pagination
-----------------------------

Domain errors derive from ``AppException`` and carry an HTTP status code.
``register_exception_handlers`` converts them into ``{"error": {...}}`` JSON.
Validation errors are handled by FastAPI. The UI renders expected form errors as
toast triggers and re-raises unexpected exceptions.

Testing and quality gates
-------------------------

- ``uv run pytest`` runs unit and integration tests against PostgreSQL.
- The CI workflow applies migrations, runs the tests, lints the frontend-related
  modules, checks JavaScript syntax, rebuilds Tailwind and builds the docs with
  ``-W``.
- Frontend safety tests reject unescaped ``innerHTML``, ``insertAdjacentHTML``
  and the Jinja ``safe`` filter.

Known gaps
----------

These are documented limitations, not guarantees of current behaviour:

- No authentication or authorization. ``X-User-ID`` is trusted as-is.
- ``article_categories.category_id`` and ``user_preferences.category_id`` have no
  supporting indexes for category-filtered feeds.
- ``GET /api/v1/preferences/categories`` is shadowed by
  ``GET /api/v1/preferences/{category_id}`` and returns 422.
- ``UserPreferenceRepository.count_by_user`` references ``func`` without a
  module-level import.
- ``summaries.article_id`` is not unique, so repeated summarization can produce
  multiple rows and break ``scalar_one_or_none`` callers.
- ``tokens_used`` is always written as zero and ``ProcessingLog`` is never
  written, so AI usage dashboards stay empty.
- Sessions remain open during LLM calls, which can exhaust the connection pool.
- ``GET /api/v1/ai/task/{id}`` returns ``PENDING`` for unknown task identifiers.
- The legacy code base still has a large Ruff backlog; CI lints the
  frontend-related modules only.
