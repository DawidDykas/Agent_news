# Agent News - Project Plan

## Overview
News aggregation and summarization system with AI-powered categorization, user preferences, and professional UI.

## Tech Stack
- **Backend**: FastAPI (Python 3.12+)
- **Database**: PostgreSQL (async with asyncpg/SQLAlchemy 2.0)
- **Task Queue**: Celery + Redis
- **Web Scraping**: crawl4ai (existing)
- **AI/ML**: LangChain with multi-provider support (OpenAI, Anthropic, Ollama)
- **Frontend**: FastAPI + Jinja2 templates + HTMX + Tailwind CSS
- **Scheduling**: Celery Beat for periodic tasks
- **Monitoring**: Built-in health checks + alerting

---

## 1. Database Schema (PostgreSQL)

### Tables

#### `sources` - RSS/URL sources
```sql
CREATE TABLE sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    source_type VARCHAR(50) NOT NULL, -- 'rss', 'html', 'api'
    category VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    fetch_interval_minutes INTEGER DEFAULT 60,
    last_fetched_at TIMESTAMPTZ,
    last_success_at TIMESTAMPTZ,
    last_error TEXT,
    consecutive_failures INTEGER DEFAULT 0,
    max_failures_before_alert INTEGER DEFAULT 3,
    headers JSONB, -- custom headers for scraping
    selectors JSONB, -- CSS selectors for content extraction
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### `articles` - Fetched articles
```sql
CREATE TABLE articles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID REFERENCES sources(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    content TEXT,
    summary TEXT,
    author VARCHAR(255),
    published_at TIMESTAMPTZ,
    fetched_at TIMESTAMPTZ DEFAULT NOW(),
    language VARCHAR(10) DEFAULT 'pl',
    word_count INTEGER,
    raw_html TEXT, -- for debugging
    metadata JSONB, -- flexible metadata
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_articles_source_id ON articles(source_id);
CREATE INDEX idx_articles_published_at ON articles(published_at DESC);
CREATE INDEX idx_articles_fetched_at ON articles(fetched_at DESC);
```

#### `categories` - Thematic categories
```sql
CREATE TABLE categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    keywords TEXT[], -- for auto-classification
    color VARCHAR(7), -- hex color for UI
    icon VARCHAR(50), -- lucide icon name
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### `article_categories` - Many-to-many
```sql
CREATE TABLE article_categories (
    article_id UUID REFERENCES articles(id) ON DELETE CASCADE,
    category_id UUID REFERENCES categories(id) ON DELETE CASCADE,
    confidence FLOAT DEFAULT 1.0, -- AI confidence score
    assigned_by VARCHAR(20) DEFAULT 'ai', -- 'ai', 'manual', 'rule'
    assigned_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (article_id, category_id)
);
```

#### `user_preferences` - User topic preferences
```sql
CREATE TABLE user_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL, -- can be email, UUID, or session
    category_id UUID REFERENCES categories(id) ON DELETE CASCADE,
    weight FLOAT DEFAULT 1.0, -- preference strength
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, category_id)
);
```

#### `summaries` - AI-generated summaries
```sql
CREATE TABLE summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id UUID REFERENCES articles(id) ON DELETE CASCADE,
    model_provider VARCHAR(50) NOT NULL, -- 'openai', 'anthropic', 'ollama'
    model_name VARCHAR(100) NOT NULL,
    summary_text TEXT NOT NULL,
    key_points TEXT[], -- bullet points
    sentiment VARCHAR(20), -- 'positive', 'negative', 'neutral'
    tokens_used INTEGER,
    processing_time_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### `processing_logs` - Audit trail
```sql
CREATE TABLE processing_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_name VARCHAR(100) NOT NULL,
    source_id UUID REFERENCES sources(id) ON DELETE SET NULL,
    article_id UUID REFERENCES articles(id) ON DELETE SET NULL,
    status VARCHAR(20) NOT NULL, -- 'started', 'success', 'failed', 'retry'
    message TEXT,
    duration_ms INTEGER,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_logs_task_created ON processing_logs(task_name, created_at DESC);
```

#### `alerts` - System alerts
```sql
CREATE TABLE alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID REFERENCES sources(id) ON DELETE CASCADE,
    alert_type VARCHAR(50) NOT NULL, -- 'fetch_failed', 'parse_error', 'rate_limit'
    severity VARCHAR(20) DEFAULT 'warning', -- 'info', 'warning', 'critical'
    message TEXT NOT NULL,
    is_resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 2. Architecture Components

### 2.1 Core Modules Structure
```
app/
├── src/
│   ├── __init__.py
│   ├── config.py              # Settings management (Pydantic Settings)
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py      # Async SQLAlchemy engine/session
│   │   ├── models.py          # SQLAlchemy ORM models
│   │   ├── repositories.py    # Data access layer
│   │   └── migrations/        # Alembic migrations
│   ├── models/
│   │   ├── __init__.py
│   │   ├── source.py          # Pydantic models for sources
│   │   ├── article.py         # Pydantic models for articles
│   │   ├── category.py        # Pydantic models for categories
│   │   ├── summary.py         # Pydantic models for summaries
│   │   └── user.py            # Pydantic models for preferences
│   ├── services/
│   │   ├── __init__.py
│   │   ├── source_service.py  # Source CRUD + validation
│   │   ├── fetch_service.py   # RSS/HTML fetching logic
│   │   ├── classification_service.py  # AI categorization
│   │   ├── summarization_service.py   # AI summarization
│   │   ├── scheduler_service.py       # Celery task definitions
│   │   └── alert_service.py   # Alert management
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── providers.py       # LangChain provider factory
│   │   ├── prompts.py         # Prompt templates
│   │   ├── classifier.py      # Category classification chain
│   │   └── summarizer.py      # Summarization chain
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── base.py            # Base scraper interface
│   │   ├── rss_scraper.py     # RSS/Atom feed parser
│   │   ├── html_scraper.py    # HTML scraping with crawl4ai
│   │   └── scraper_factory.py # Source-type router
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── sources.py     # Source CRUD endpoints
│   │   │   ├── articles.py    # Article browsing/filtering
│   │   │   ├── categories.py  # Category management
│   │   │   ├── preferences.py # User preferences
│   │   │   ├── summaries.py   # Summary endpoints
│   │   │   ├── dashboard.py   # Dashboard stats
│   │   │   └── health.py      # Health checks
│   │   ├── dependencies.py    # FastAPI dependencies
│   │   └── middleware.py      # CORS, logging, errors
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── celery_app.py      # Celery configuration
│   │   ├── fetch_tasks.py     # Periodic fetch tasks
│   │   ├── process_tasks.py   # Classification/summarization
│   │   └── maintenance_tasks.py # Cleanup, health checks
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── templates/         # Jinja2 templates
│   │   │   ├── base.html
│   │   │   ├── dashboard.html
│   │   │   ├── sources.html
│   │   │   ├── articles.html
│   │   │   ├── categories.html
│   │   │   └── settings.html
│   │   └── static/            # CSS, JS, images
│   └── utils/
│       ├── __init__.py
│       ├── scraping.py        # Existing crawl4ai wrapper
│       ├── rss.py             # RSS parsing utilities
│       ├── text.py            # Text processing helpers
│       └── datetime.py        # Date parsing utilities
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── scripts/
│   ├── init_db.py
│   ├── seed_categories.py
│   └── dev_server.py
└── main.py                    # FastAPI app entry point
```

---

## 3. Key Features Implementation Plan

### Phase 1: Foundation (Week 1-2)
- [ ] PostgreSQL + Alembic setup
- [ ] SQLAlchemy models + repositories
- [ ] FastAPI app with config, middleware, health checks
- [ ] Celery + Redis configuration
- [ ] Basic source CRUD API
- [ ] Database seeding script for default categories

### Phase 2: Fetching Pipeline (Week 2-3)
- [ ] RSS scraper (feedparser + crawl4ai fallback)
- [ ] HTML scraper (crawl4ai enhancement)
- [ ] Source validation endpoint (test URL/RSS before saving)
- [ ] Celery tasks for periodic fetching
- [ ] Fetch scheduling per source (configurable intervals)
- [ ] Error tracking + consecutive failure counting
- [ ] Alert generation for failed sources

### Phase 3: AI Processing (Week 3-4)
- [ ] LangChain provider factory (OpenAI, Anthropic, Ollama)
- [ ] Category classification chain (few-shot + structured output)
- [ ] Summarization chain (map-reduce for long articles)
- [ ] Key points extraction
- [ ] Sentiment analysis
- [ ] Processing pipeline: fetch → classify → summarize → store
- [ ] Token usage tracking + cost estimation

### Phase 4: User Preferences & Filtering (Week 4)
- [ ] User preference API (CRUD)
- [ ] Article filtering by user preferences
- [ ] Personalized feed endpoint
- [ ] Category management UI

### Phase 5: Professional UI (Week 4-5)
- [ ] Dashboard with stats (articles fetched, sources health, AI usage)
- [ ] Source management (list, add, edit, delete, test, toggle)
- [ ] Article browser (filter by category, date, source, search)
- [ ] Article detail view (original + summary + key points)
- [ ] Category management
- [ ] Settings page (AI provider config, fetch intervals)
- [ ] Real-time updates via HTMX polling/SSE
- [ ] Responsive design with Tailwind CSS

### Phase 6: Monitoring & Polish (Week 5)
- [ ] Health check endpoints
- [ ] Prometheus metrics (optional)
- [ ] Log aggregation structure
- [ ] Rate limiting
- [ ] API documentation (OpenAPI/Swagger)
- [ ] Docker compose for local dev
- [ ] CI/CD pipeline

---

## 4. Celery Tasks Design

### Periodic Tasks (Celery Beat)
```python
# tasks/schedule.py
beat_schedule = {
    'fetch-all-sources': {
        'task': 'app.tasks.fetch_tasks.fetch_due_sources',
        'schedule': 300.0,  # Every 5 minutes check what's due
    },
    'process-pending-articles': {
        'task': 'app.tasks.process_tasks.process_unclassified_articles',
        'schedule': 60.0,   # Every minute
    },
    'cleanup-old-logs': {
        'task': 'app.tasks.maintenance_tasks.cleanup_processing_logs',
        'schedule': 86400.0,  # Daily
    },
    'health-check-sources': {
        'task': 'app.tasks.maintenance_tasks.check_source_health',
        'schedule': 3600.0,  # Hourly
    },
}
```

### Task Definitions
- `fetch_source(source_id)` - Fetch single source, parse articles, store
- `fetch_due_sources()` - Query sources where `last_fetched_at + interval < now`
- `classify_article(article_id)` - AI categorization
- `summarize_article(article_id)` - AI summarization
- `process_article(article_id)` - Full pipeline (classify + summarize)
- `check_source_health()` - Alert on consecutive failures

---

## 5. AI/LangChain Integration

### Provider Factory Pattern
```python
# ai/providers.py
class LLMProviderFactory:
    @staticmethod
    def create(provider: str, model: str, **kwargs) -> BaseLanguageModel:
        if provider == "openai":
            return ChatOpenAI(model=model, **kwargs)
        elif provider == "anthropic":
            return ChatAnthropic(model=model, **kwargs)
        elif provider == "ollama":
            return ChatOllama(model=model, **kwargs)
        raise ValueError(f"Unknown provider: {provider}")
```

### Classification Chain
- Input: article title + content (truncated)
- Output: structured JSON with categories + confidence scores
- Few-shot examples for Polish/English content
- Fallback to keyword-based if AI fails

### Summarization Chain
- Map-reduce for articles > 3000 tokens
- Output: summary (2-3 paragraphs) + key points (3-5 bullets) + sentiment
- Language detection for prompt selection

---

## 6. API Endpoints

### Sources
- `GET /api/sources` - List with pagination, filters
- `POST /api/sources` - Create (with validation)
- `GET /api/sources/{id}` - Detail
- `PATCH /api/sources/{id}` - Update
- `DELETE /api/sources/{id}` - Delete
- `POST /api/sources/{id}/test` - Test fetch
- `POST /api/sources/{id}/toggle` - Activate/deactivate

### Articles
- `GET /api/articles` - Filtered, paginated list
- `GET /api/articles/{id}` - Detail with summary
- `GET /api/articles/feed` - Personalized feed (user preferences)
- `GET /api/articles/stats` - Dashboard statistics

### Categories
- `GET /api/categories` - List all
- `POST /api/categories` - Create
- `PATCH /api/categories/{id}` - Update
- `DELETE /api/categories/{id}` - Delete

### Preferences
- `GET /api/preferences` - User preferences
- `POST /api/preferences` - Add/update preference
- `DELETE /api/preferences/{category_id}` - Remove

### Summaries
- `GET /api/articles/{id}/summary` - Get/create summary
- `POST /api/articles/{id}/regenerate-summary` - Regenerate with different model

### Dashboard
- `GET /api/dashboard/stats` - Overview stats
- `GET /api/dashboard/source-health` - Source status grid
- `GET /api/dashboard/ai-usage` - Token usage charts

---

## 7. UI Design (FastAPI + HTMX + Tailwind)

### Pages
1. **Dashboard** - Stats cards, source health grid, recent articles, AI usage
2. **Sources** - Table with inline edit, test button, status badges
3. **Articles** - Card/list view, filters sidebar, infinite scroll
4. **Article Detail** - Split view: original | summary + key points
5. **Categories** - Management with color/icon pickers
6. **Settings** - AI provider config, default fetch interval, language

### Components
- Source status indicator (green/yellow/red)
- Article category chips
- Loading skeletons
- Toast notifications
- Confirmation modals
- Responsive tables/cards

---

## 8. Configuration (Pydantic Settings)

```python
# config.py
class Settings(BaseSettings):
    # Database
    database_url: PostgresDsn
    
    # Redis/Celery
    redis_url: RedisDsn
    celery_broker_url: RedisDsn
    celery_result_backend: RedisDsn
    
    # AI Providers
    openai_api_key: Optional[SecretStr] = None
    anthropic_api_key: Optional[SecretStr] = None
    ollama_base_url: str = "http://localhost:11434"
    default_ai_provider: str = "ollama"
    default_ai_model: str = "llama3.1"
    
    # Scraping
    default_fetch_interval: int = 60
    request_timeout: int = 30
    max_concurrent_fetches: int = 10
    
    # App
    secret_key: SecretStr
    debug: bool = False
    log_level: str = "INFO"
```

---

## 9. Development Setup

### Docker Compose (docker-compose.yml)
```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: agent_news
      POSTGRES_USER: agent_news
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
  
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
  
  ollama:
    image: ollama/ollama:latest
    volumes:
      - ollama_data:/root/.ollama
    ports:
      - "11434:11434"
  
  api:
    build: .
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    volumes:
      - ./app:/app
    ports:
      - "8000:8000"
    depends_on: [postgres, redis]
    env_file: .env
  
  worker:
    build: .
    command: celery -A app.tasks.celery_app worker --loglevel=info
    volumes:
      - ./app:/app
    depends_on: [postgres, redis]
    env_file: .env
  
  beat:
    build: .
    command: celery -A app.tasks.celery_app beat --loglevel=info
    volumes:
      - ./app:/app
    depends_on: [postgres, redis]
    env_file: .env

volumes:
  postgres_data:
  ollama_data:
```

---

## 10. Testing Strategy

- **Unit**: Services, scrapers, AI chains (pytest + mock)
- **Integration**: API endpoints, database operations (testcontainers)
- **E2E**: Critical user flows (Playwright)
- **Load**: Celery task throughput (locust)

---

## 11. Deployment Considerations

- **Production**: Docker + docker-compose or Kubernetes
- **Reverse Proxy**: Nginx/Traefik with SSL
- **Monitoring**: Prometheus + Grafana (optional)
- **Logging**: Structured JSON logs → Loki/ELK
- **Backups**: PostgreSQL pg_dump cron
- **Secrets**: Docker secrets or Vault

---

## 12. Immediate Next Steps

1. **Add dependencies** to pyproject.toml:
   - `fastapi`, `uvicorn`, `sqlalchemy[asyncio]`, `asyncpg`
   - `alembic`, `pydantic-settings`, `python-multipart`
   - `celery`, `redis`, `flower` (monitoring)
   - `langchain`, `langchain-openai`, `langchain-anthropic`, `langchain-ollama`
   - `feedparser`, `httpx`, `beautifulsoup4`
   - `jinja2`, `python-dotenv`

2. **Create config.py** with Pydantic Settings

3. **Set up SQLAlchemy models** + Alembic

4. **Build FastAPI app** with basic structure

5. **Implement source CRUD** + validation

6. **Add Celery** with first fetch task

---

## Questions for Clarification

1. **Authentication**: Do you need user auth (JWT/OAuth) or single-user/session-based?
2. **Multi-tenancy**: Will multiple users share the system with isolated data?
3. **Export**: Need export features (PDF, JSON, email digest)?
4. **Notifications**: Email/Slack/webhook alerts for source failures?
5. **Search**: Full-text search on articles (PostgreSQL tsvector or Meilisearch)?