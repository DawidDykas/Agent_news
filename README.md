# Agent News

Agent News is a self-hosted news aggregation and AI summarization platform. It
collects articles from RSS feeds and HTML pages, classifies them by title,
filters them against user preferences, and generates summaries only for relevant
content.

The project ships with a FastAPI backend, a server-rendered web UI, Celery
workers for background processing, and a Docker Compose stack for local or
single-node deployment.

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Celery](https://img.shields.io/badge/Celery-Redis-37814A?logo=celery&logoColor=white)](https://docs.celeryq.dev/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)
[![GitHub last commit](https://img.shields.io/github/last-commit/DawidDykas/Agent_news)](https://github.com/DawidDykas/Agent_news/commits/main)
[![GitHub repo size](https://img.shields.io/github/repo-size/DawidDykas/Agent_news)](https://github.com/DawidDykas/Agent_news)

## Highlights

- **Multi-source ingestion** — RSS feeds and HTML pages, with per-source fetch
  intervals and health tracking.
- **Title-first AI classification** — the model first classifies article titles,
  so expensive summarization is not run for every article.
- **Preference-aware summarization** — summaries are generated only for articles
  whose categories match configured user preferences.
- **Multiple AI providers** — OpenCode Go, OpenAI, and Anthropic through
  a common LangChain provider factory.
- **Personalized feed** — articles are filtered by the current user's preferred
  categories.
- **Category summaries and email reports** — scheduled digests delivered through
  SMTP, with Mailpit available for local testing.
- **Web UI and REST API** — dashboard, source management, category management,
  preferences, article feed, AI settings, and OpenAPI documentation.
- **Background processing** — Celery workers and Celery Beat handle fetching,
  classification, summarization, reports, and health checks.

## Architecture

```mermaid
flowchart LR
    S[RSS / HTML sources] --> F[Celery fetch workers]
    F --> DB[(PostgreSQL)]
    DB --> C[Title classification]
    C --> P{Matches preferences?}
    P -- yes --> SUM[AI summarization]
    P -- no --> KEEP[Keep classified only]
    SUM --> DB
    DB --> UI[FastAPI UI / REST API]
    DB --> R[Category summaries and reports]
    R --> SMTP[SMTP / Mailpit]
    F -.-> REDIS[(Redis)]
    C -.-> REDIS
    SUM -.-> REDIS
```

Main components:

| Component | Responsibility |
| --- | --- |
| FastAPI (`app/`) | REST API, HTML UI, settings, health checks |
| Celery worker | Fetches sources, classifies titles, summarizes articles |
| Celery Beat | Schedules periodic fetch, processing, and report tasks |
| Redis | Celery broker/result backend and distributed locks |
| PostgreSQL | Sources, articles, categories, preferences, summaries, reports |
| Mailpit | Local SMTP catcher for development |

### Package map

```mermaid
flowchart TD
    subgraph Entrypoints
        API[FastAPI REST API]
        UI[Server-rendered UI]
        W[Celery workers and Beat]
    end

    subgraph Application
        SVC[Services]
        AI[AI pipeline]
        SCH[Pydantic schemas]
    end

    subgraph Infrastructure
        DB[(PostgreSQL)]
        REDIS[(Redis)]
        LLM[LLM providers]
        SMTP[SMTP]
    end

    API --> SVC
    UI --> SVC
    W --> SVC
    W --> AI
    SVC --> SCH
    SVC --> DB
    SVC --> AI
    SVC --> REDIS
    SVC --> SMTP
    AI --> LLM
    W --> REDIS
```

### Data model

```mermaid
erDiagram
    SOURCE ||--o{ ARTICLE : publishes
    ARTICLE ||--o{ ARTICLE_CATEGORY : tagged_with
    CATEGORY ||--o{ ARTICLE_CATEGORY : groups
    CATEGORY ||--o{ USER_PREFERENCE : selected_in
    ARTICLE ||--o{ SUMMARY : summarized_by
    CATEGORY ||--o{ CATEGORY_SUMMARY : aggregates
    ARTICLE ||--o{ PROCESSING_LOG : logs
    SOURCE ||--o{ ALERT : raises
```

## Tech stack

- Python 3.12+ / FastAPI / Uvicorn
- SQLAlchemy 2.x and Alembic
- Celery with Redis
- LangChain with OpenAI-compatible and Anthropic integrations
- Jinja2, HTMX, and Tailwind CSS
- Docker Compose

## Project layout

```text
app/
  ai/             AI classifiers, summarizers, prompts, provider factory
  api/            REST API routes and server-rendered UI routes
  core/           Shared exceptions, pagination, and utilities
  db/             SQLAlchemy models, repositories, and sessions
  schemas/        Pydantic request/response schemas
  scrapers/       RSS and HTML scrapers
  services/       Application services
  ui/             Jinja2 templates and static assets
  workers/        Celery app and background tasks
alembic/          Database migrations
tests/            Unit and integration tests
docs/             Sphinx documentation
```

## Getting started

### Prerequisites

- Docker Engine with Docker Compose
- Optional: Python 3.12+ and `uv` for development outside Docker

### Start the stack

```bash
git clone https://github.com/DawidDykas/Agent_news.git
cd Agent_news
cp .env.example .env
```

Edit `.env` locally and fill in the values you need (AI provider credentials,
SMTP settings, and secrets). Never commit `.env` or real credentials.

```bash
docker compose up -d --build
```

The API container applies Alembic migrations before starting. Workers and Beat
wait for the API health check, so they do not start against an uninitialized
service.

### Create the operator account

The UI and the REST API require a signed-in session. Create the account once,
after the first start:

```bash
docker compose exec api python -m app.cli create-admin --username admin
```

The command prompts for the password twice and enforces a 12-character
minimum. It refuses a duplicate username (case-insensitively) and returns exit
code `1` for a duplicate and `2` for a weak password, so it is safe to run from
a script with `--password-stdin`. The first account also adopts the preference
rows stored under the pre-auth `anonymous` identifier.

### URLs

| Service | URL |
| --- | --- |
| Web UI | http://localhost:9191 |
| OpenAPI docs | http://localhost:9191/docs |
| Liveness | http://localhost:9191/api/v1/health/live |
| Readiness | http://localhost:9191/api/v1/health/ready |
| Mailpit UI | http://localhost:8025 |

### Stop the stack

```bash
docker compose down
```

Use `docker compose down -v` only when you intentionally want to remove local
persistent volumes. This deletes stored application data.

## AI processing pipeline

1. **Fetch** — Celery fetches due sources and stores new articles.
2. **Classify titles in batches** — up to 50 unclassified titles are sent to
   the configured model in one call, using titles only. The resulting
   categories are persisted.
3. **Apply preferences** — the worker checks whether an article's categories
   intersect the configured user preferences.
4. **Summarize relevant articles** — only matching articles are summarized.
   Non-matching articles remain classified but are not summarized.
5. **Store results** — the summary, key points, sentiment, provider, and model
   metadata are saved for the feed and reports.

```mermaid
sequenceDiagram
    autonumber
    participant Beat as Celery Beat
    participant Worker
    participant Redis
    participant DB as PostgreSQL
    participant LLM

    Beat->>Worker: process_unprocessed()
    Worker->>Redis: acquire title-classification lock
    Worker->>DB: load unclassified titles
    Worker->>LLM: classify titles only
    LLM-->>Worker: category assignments
    Worker->>DB: persist classifications
    Worker->>DB: load articles matching preferences
    Worker->>Redis: acquire summarization lock
    Worker->>LLM: summarize article
    LLM-->>Worker: summary and key points
    Worker->>DB: persist summary metadata
    Worker->>Redis: release locks
```

The classification and summarization stages are protected by Redis locks to
avoid duplicate work when multiple workers or overlapping schedules run.

Celery Beat runs the pipeline automatically. The manual "process" action in the
UI is optional.

### Supported providers

Provider, model, and summary language are configured in the web UI. Supported
provider types are:

- **OpenCode Go** — uses the OpenCode Go inference endpoint and API key.
- **OpenAI** — API key required.
- **Anthropic** — API key required.

Provider credentials are read from environment variables and are never stored in
the README or templates.

## Configuration

Configuration is provided through environment variables. Start from
`.env.example` and keep real values in a local `.env` file.

Common settings:

| Variable | Purpose |
| --- | --- |
| `APP_NAME` | Application name shown in the UI and API |
| `DEBUG` | Enable or disable debug mode |
| `SECURITY__SECRET_KEY` | Signing key for the session cookie; **required** outside local dev |
| `SECURITY__SESSION_TTL_DAYS` | Session lifetime in days (default `7`) |
| `SECURITY__COOKIE_SECURE` | Set `true` when the app is served over HTTPS |
| `SECURITY__MAX_FAILED_LOGINS` / `SECURITY__LOGIN_LOCKOUT_MINUTES` | Login throttle (default 5 attempts / 5 minutes) |
| `AI__SUMMARY_LANGUAGE` | Summary language (`en`, `pl`, or `zh`) |
| `AI__TEMPERATURE` | Sampling temperature for AI calls |
| `AI__DEFAULT_MODEL` | Initial default model |
| `AI__OPENCODE_BASE_URL` | OpenCode-compatible inference base URL |
| `AI__OPENCODE_API_KEY` | OpenCode API key |
| `AI__OPENCODE_REASONING_EFFORT` | Reasoning effort for supported models |
| `OPENAI_API_KEY` | OpenAI API key, if used |
| `ANTHROPIC_API_KEY` | Anthropic API key, if used |
| `EMAIL__HOST` / `EMAIL__PORT` | SMTP server and port |
| `EMAIL__USERNAME` / `EMAIL__PASSWORD` | SMTP credentials |
| `EMAIL__SENDER` / `EMAIL__RECIPIENT` | Report sender and recipient |
| `REPORT__TIMEZONE` | IANA timezone for report send times (default `Europe/Warsaw`) |
| `CELERY_AUTOSCALE_MIN` / `CELERY_AUTOSCALE_MAX` | Worker process range (autoscale) |
| `CELERY_WORKER_PREFETCH_MULTIPLIER` | Tasks reserved per process (1 for autoscale) |

Database and Redis connection settings are also environment-driven; see
`.env.example` for the complete list. The Compose defaults are intended for
local development only and must be replaced for any shared or production
deployment; the PostgreSQL, Redis and Mailpit ports are published on
`127.0.0.1` only (`POSTGRES_BIND_HOST`, `REDIS_BIND_HOST`,
`MAILPIT_BIND_HOST`).

## Authentication

`/login` issues an HttpOnly, SameSite=Lax session cookie signed with
`SECURITY__SECRET_KEY`; `/logout` expires it. Every page redirects to the login
form when the session is missing, HTMX partials receive `HX-Redirect`, and
`/api/v1` calls answer `401` with `WWW-Authenticate: Cookie`. Failed sign-ins are
throttled per username and client IP, and the response never reveals whether an
account exists.

Rotate `SECURITY__SECRET_KEY` to invalidate every session at once (for example
after a suspected leak). The three placeholders shipped in `.env.example` and
`docker-compose.yml` are rejected: with `DEBUG=false` the process refuses to
start (`InsecureSessionKeyError`) until the key is replaced, so a Compose
deployment can never sign sessions with a key everyone can read.

## Web UI

The UI includes:

- **Dashboard** — processing stats, source health, and AI usage.
- **Sources** — add, edit, test, toggle, and fetch RSS/HTML sources.
- **Categories** — manage the category taxonomy used by classification.
- **Preferences** — choose which categories drive the personalized feed and
  which articles are eligible for summarization.
- **Feed** — articles filtered by the current user's preferences.
- **Articles** — article list, detail view, and processing status.
- **Summaries** — generated category summaries.
- **Alerts** — review and resolve system alerts.
- **Settings** — AI provider/model, summary language, SMTP, report schedules,
  and processing options.

### Screenshots

All screenshots show the signed-in UI of the Docker Compose stack on
`http://localhost:9191`; every page requires a session, so sign in first.

| Dashboard | Personalized feed |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard.png) | ![Personalized feed](docs/screenshots/feed.png) |
| **Articles** | **Article detail** |
| ![Articles](docs/screenshots/articles.png) | ![Article detail](docs/screenshots/article-detail.png) |

<details>
<summary>More screenshots — sources, categories, summaries, preferences, alerts, settings</summary>

| Sources | Categories |
| --- | --- |
| ![Sources](docs/screenshots/sources.png) | ![Categories](docs/screenshots/categories.png) |
| **Summaries** | **Preferences** |
| ![Summaries](docs/screenshots/summaries.png) | ![Preferences](docs/screenshots/preferences.png) |
| **Alerts** | **Settings** |
| ![Alerts](docs/screenshots/alerts.png) | ![Settings](docs/screenshots/settings.png) |

</details>

## REST API

Interactive documentation is available at `/docs`. The API is organized under
`/api/v1` and includes:

- Health and readiness checks
- Source management and test fetches
- Category and preference management
- Article feed and article details
- AI processing, model discovery, queue status, and summary regeneration
- Category summaries and report delivery
- Alerts and dashboard statistics

The UI uses the same API and adds HTML partial endpoints for HTMX updates.

## Development

### Local environment

```bash
uv sync --extra dev
```

Run the API locally:

```bash
uv run uvicorn app.main:app --reload
```

The application still needs the configured background services (database,
Redis, and optionally SMTP) to be reachable.

### Frontend assets

Templates live in `app/ui/templates`, translations in `app/ui/locales`, and
browser code in `app/static/js`. Tailwind is compiled to
`app/static/css/app.css`, which is committed:

```bash
npm ci
npm run build      # rebuild app/static/css/app.css
npm run lint:js    # node --check every module
```

HTMX and Alpine are vendored in `app/static/vendor`, so the UI makes no CDN
requests at runtime.

### Tests

```bash
uv run pytest
```

The default pytest configuration uses `tests/` and enables async tests.

### Linting and formatting

```bash
uv run ruff check .
uv run ruff format --check .
```

### Migrations

```bash
uv run alembic upgrade head
```

Create a new migration after changing SQLAlchemy models:

```bash
uv run alembic revision --autogenerate -m "describe change"
```

### Docker rebuilds

The application code is copied into the image at build time. After changing
Python code, rebuild the affected services:

```bash
docker compose up -d --build
```

## Operations

- Inspect logs: `docker compose logs -f api worker beat`
- Check Celery workers: `docker compose exec worker celery -A app.workers.celery_app inspect ping`
- Mailpit captures development email and exposes it at http://localhost:8025.
- The API health check is used by Compose and by the container health check.

## Security notes

- Keep `.env` local. Do not commit API keys, SMTP passwords, database passwords,
  or application secrets.
- The UI and API do not include authentication by default. Put the application
  behind a reverse proxy or add an authentication layer before exposing it to a
  network.
- CORS and the optional `X-User-ID` header are development conveniences. Review
  both before deploying to a shared environment.
- Rotate any credential that has ever been committed or shared.

## License

Apache License 2.0. See [LICENSE](LICENSE).
