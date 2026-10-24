from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_user_id
from app.config import get_settings
from app.db.models import Article, Category, Source, SourceStatus, SourceType, UserPreference
from app.db.repositories.source import SourceRepository
from app.db.repositories.category import CategoryRepository
from app.db.repositories.preference import UserPreferenceRepository
from app.schemas.source import SourceCreate, SourceUpdate, SourceTestRequest
from app.services.source_service import SourceService

router = APIRouter(tags=["ui"])


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    stats = await get_dashboard_stats(db)
    stats_dict = {
        'active_sources': stats.active_sources,
        'articles_24h': stats.articles_24h,
        'unresolved_alerts': stats.unresolved_alerts,
        'ai_tokens': stats.ai_tokens,
    }
    # Render template manually to avoid Jinja2 cache issues with unhashable context
    template = templates.get_template("dashboard.html")
    html = template.render(request=request, stats=stats_dict)
    return HTMLResponse(content=html)


@router.get("/dashboard/partial", response_class=HTMLResponse)
async def dashboard_partial(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    stats = await get_dashboard_stats(db)
    return templates.TemplateResponse("partials/dashboard_stats.html", {"request": request, "stats": stats})


@router.get("/sources", response_class=HTMLResponse)
async def sources_page(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    sources, total = await get_sources_list(db)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return templates.TemplateResponse("sources.html", {
        "request": request, 
        "sources": sources,
        "categories": categories,
        "pagination": type('obj', (object,), {'total': total, 'limit': 20, 'offset': 0})()
    })


@router.get("/sources/partial", response_class=HTMLResponse)
async def sources_partial(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    source_type: Optional[str] = None,
    status: Optional[str] = None,
    action: Optional[str] = None,
    id: Optional[str] = None
):
    from app.ui.templates import templates
    
    if action == "create":
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "create",
            "categories": categories
        })
    
    if action == "edit" and id:
        source = SourceRepository(db).get(id)
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "edit",
            "source": source,
            "categories": categories
        })
    
    if action == "test" and id:
        source = SourceRepository(db).get(id)
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "test",
            "source": source
        })
    
    if action == "toggle" and id:
        source_repo = SourceRepository(db)
        source = source_repo.toggle_source(id)
        sources, total = await get_sources_list(db, limit=20, offset=0)
        return templates.TemplateResponse("partials/sources_table.html", {
            "request": request, 
            "sources": sources,
            "pagination": type('obj', (object,), {'total': total, 'limit': 20, 'offset': 0})()
        })
    
    if action == "fetch-all":
        from app.workers.tasks.fetch import fetch_all_active_sources
        fetch_all_active_sources.delay()
        from fastapi.responses import JSONResponse
        return JSONResponse({"message": "Pobieranie wszystkich źródeł rozpoczęte"})
    
    # List sources
    source_type_enum = SourceType(source_type) if source_type else None
    status_enum = SourceStatus(status) if status else None
    
    sources, total = await get_sources_list(db, limit, offset, search, source_type_enum, status_enum)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    
    pagination = type('obj', (object,), {'total': total, 'limit': limit, 'offset': offset})()
    
    return templates.TemplateResponse("partials/sources_table.html", {
        "request": request,
        "sources": sources,
        "categories": categories,
        "pagination": pagination
    })


@router.get("/articles", response_class=HTMLResponse)
async def articles_page(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    articles, total = await get_articles_list(db)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return templates.TemplateResponse("articles.html", {
        "request": request,
        "articles": articles,
        "categories": categories,
        "pagination": type('obj', (object,), {'total': total, 'limit': 20, 'offset': 0})()
    })


@router.get("/articles/partial", response_class=HTMLResponse)
async def articles_partial(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    category: Optional[str] = None,
    date_filter: Optional[str] = None,
    action: Optional[str] = None
):
    from app.ui.templates import templates
    
    if action == "ai-process-batch":
        from app.workers.tasks.ai import process_unprocessed_articles
        process_unprocessed_articles.delay(limit)
        from fastapi.responses import JSONResponse
        return JSONResponse({"message": f"Przetwarzanie batchowe rozpoczęte dla {limit} artykułów"})
    
    articles, total = await get_articles_list(db, limit, offset, search, category, date_filter)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    
    pagination = type('obj', (object,), {'total': total, 'limit': limit, 'offset': offset})()
    
    return templates.TemplateResponse("partials/articles_table.html", {
        "request": request,
        "articles": articles,
        "categories": categories,
        "pagination": pagination
    })


@router.get("/categories", response_class=HTMLResponse)
async def categories_page(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return templates.TemplateResponse("categories.html", {"request": request, "categories": categories})


@router.get("/categories/partial", response_class=HTMLResponse)
async def categories_partial(
    request: Request,
    db: Session = Depends(get_db),
    action: Optional[str] = None,
    id: Optional[str] = None
):
    from app.ui.templates import templates
    
    if action == "create":
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "create"
        })
    
    if action == "edit" and id:
        category = db.execute(select(Category).where(Category.id == id)).scalar_one_or_none()
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "edit",
            "category": category
        })
    
    if action == "toggle" and id:
        category = db.execute(select(Category).where(Category.id == id)).scalar_one_or_none()
        if category:
            category.is_active = not category.is_active
            db.commit()
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return templates.TemplateResponse("partials/categories_grid.html", {
            "request": request, 
            "categories": categories
        })
    
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return templates.TemplateResponse("partials/categories_grid.html", {
        "request": request, 
        "categories": categories
    })


@router.get("/preferences", response_class=HTMLResponse)
async def preferences_page(
    request: Request, 
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    from app.ui.templates import templates
    preferences = await get_user_preferences(db, user_id)
    return templates.TemplateResponse("preferences.html", {
        "request": request, 
        "preferences": preferences
    })


@router.get("/preferences/partial", response_class=HTMLResponse)
async def preferences_partial(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    action: Optional[str] = None
):
    from app.ui.templates import templates
    
    if action == "create":
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return templates.TemplateResponse("partials/modals.html", {
            "request": request, 
            "action": "create",
            "categories": categories
        })
    
    preferences = await get_user_preferences(db, user_id)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return templates.TemplateResponse("partials/preferences_grid.html", {
        "request": request, 
        "preferences": preferences,
        "categories": categories
    })


@router.get("/feed", response_class=HTMLResponse)
async def feed_page(
    request: Request, 
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    from app.ui.templates import templates
    from app.services.article_service import ArticleService
    
    service = ArticleService(db)
    page = service.get_feed(user_id, limit=20, offset=0)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    
    return templates.TemplateResponse("feed.html", {
        "request": request,
        "articles": page.items,
        "categories": categories,
        "pagination": page
    })


@router.get("/feed/partial", response_class=HTMLResponse)
async def feed_partial(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    limit: int = 20,
    offset: int = 0,
    category: Optional[str] = None,
    refresh: bool = False
):
    from app.ui.templates import templates
    from app.services.article_service import ArticleService
    
    service = ArticleService(db)
    page = service.get_feed(user_id, limit=limit, offset=offset, category_id=category)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    
    return templates.TemplateResponse("partials/feed_articles.html", {
        "request": request,
        "articles": page.items,
        "categories": categories,
        "pagination": page
    })


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, db: Session = Depends(get_db)):
    from app.ui.templates import templates
    settings = get_settings()
    return templates.TemplateResponse("settings.html", {
        "request": request, 
        "settings": settings
    })


async def get_dashboard_stats(db: Session):
    from datetime import datetime, timedelta
    sources_count = db.execute(select(func.count(Source.id)).where(Source.status == SourceStatus.ACTIVE)).scalar()
    articles_24h = db.execute(
        select(func.count(Article.id)).where(Article.fetched_at >= datetime.now() - timedelta(days=1))
    ).scalar()
    alerts_count = db.execute(select(func.count(Source.id)).where(Source.consecutive_failures > 0)).scalar()
    
    return type('obj', (object,), {
        'active_sources': sources_count,
        'articles_24h': articles_24h,
        'unresolved_alerts': alerts_count,
        'ai_tokens': 0
    })()


async def get_sources_list(
    db: Session, 
    limit: int = 20, 
    offset: int = 0,
    search: Optional[str] = None,
    source_type: Optional[SourceType] = None,
    status: Optional[SourceStatus] = None
):
    from app.services.source_service import SourceService
    service = SourceService(db)
    page = service.list_sources(limit=limit, offset=offset, search=search, source_type=source_type, status=status)
    return page.items, page.total


async def get_articles_list(
    db: Session,
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    category: Optional[str] = None,
    date_filter: Optional[str] = None
):
    from sqlalchemy import select, func
    from app.db.models import ArticleCategory
    
    stmt = select(Article).where(Article.summary.is_not(None)).order_by(Article.fetched_at.desc())
    
    if search:
        search_term = f"%{search}%"
        stmt = stmt.where(Article.title.ilike(search_term))
    
    if category:
        subq = select(ArticleCategory.article_id).where(ArticleCategory.category_id == category)
        stmt = stmt.where(Article.id.in_(subq))
    
    if date_filter:
        from datetime import datetime, timedelta
        days = int(date_filter.rstrip('d'))
        stmt = stmt.where(Article.fetched_at >= func.now() - func.interval(days=days))
    
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar()
    items = list(db.execute(stmt.offset(offset).limit(limit)).scalars().all())
    
    return items, total


async def get_user_preferences(db: Session, user_id: str):
    prefs = db.execute(
        select(UserPreference).where(UserPreference.user_id == user_id)
    ).scalars().all()
    
    # Load category relationships
    for pref in prefs:
        pref.category = db.execute(select(Category).where(Category.id == pref.category_id)).scalar_one_or_none()
    
    return prefs