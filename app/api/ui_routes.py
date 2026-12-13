"""Server-rendered pages and HTMX partials for the web UI."""

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user_id, get_db
from app.auth.passwords import (
    WeakPasswordError,
    burn_verification_time,
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.auth.session import get_codec
from app.auth.throttle import LoginThrottle
from app.config import get_settings
from app.db.models import (
    Article,
    Category,
    Source,
    SourceStatus,
    SourceType,
    Summary,
    UserPreference,
    AppSetting,
    CategorySummary,
    ReportSchedule,
)
from app.db.models.alert import Alert, AlertSeverity
from app.db.repositories.source import SourceRepository
from app.db.models.user import User
from app.db.repositories.user import UserRepository
from app.services.alert_service import AlertService
from app.services.category_service import CategoryService
from app.services.preference_service import UserPreferenceService
from app.services.report_schedule import (
    format_report_time,
    next_daily_send_at,
    parse_report_time,
)
from app.services.article_queue import preferred_category_ids
from app.services.report_templates import (
    DEFAULT_TEMPLATE,
    TEMPLATE_SLUGS,
    TEMPLATES,
    build_report_context,
    category_preference_weights,
    render_report_html,
)
from app.services.source_service import SourceService
from app.ui.i18n import translate_text

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ui"])


@dataclass(frozen=True)
class Pagination:
    """Template view model for one page of results.

    :param total: Total number of matching rows.
    :param limit: Page size.
    :param offset: Number of rows skipped.
    """

    total: int
    limit: int
    offset: int


@dataclass(frozen=True)
class DashboardStats:
    """Counters shown on the overview tiles.

    :param active_sources: Number of active sources.
    :param articles_24h: Articles fetched in the last day.
    :param ai_tokens: Tokens spent on summaries.
    """

    active_sources: int
    articles_24h: int
    ai_tokens: int

OPENCODE_BASE_URL = "https://opencode.ai/inference/go/openai/v1"


_throttle: LoginThrottle | None = None


def _login_throttle() -> LoginThrottle:
    """Return the process-wide login throttle configured from the settings.

    :returns: Cached throttle instance.
    :rtype: LoginThrottle
    """
    global _throttle
    if _throttle is None:
        security = get_settings().security
        _throttle = LoginThrottle(
            max_attempts=security.max_failed_logins,
            window_seconds=security.login_lockout_minutes * 60,
        )
    return _throttle


def _safe_next(value: str) -> str:
    """Restrict the post-login redirect to local paths.

    :param value: Requested destination from the form or query string.
    :returns: Destination when it is a local path, otherwise ``/dashboard``.
    :rtype: str
    """
    if not value.startswith("/") or value.startswith("//") or value.startswith("/\\"):
        return "/dashboard"
    return value


def _render_login(
    request: Request,
    *,
    error: str | None = None,
    next_path: str = "/dashboard",
    submitted_username: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """Render the login form with an optional error message.

    :param request: Incoming request.
    :param error: Localised failure message.
    :param next_path: Destination to resume after a successful sign-in.
    :param submitted_username: Value to keep in the username field.
    :param status_code: HTTP status for the rendered page.
    :returns: Rendered login page.
    :rtype: HTMLResponse
    """
    page = _render_template(
        "login.html",
        request,
        {
            "error": error,
            "next_path": next_path,
            "submitted_username": submitted_username,
        },
    )
    page.status_code = status_code
    return page


@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    next_path: str = Query("/dashboard", alias="next"),
) -> Response:
    """Render the login form, or bounce a signed-in operator to the app.

    :param request: Incoming request.
    :param next_path: Destination to resume after signing in.
    :returns: Login page or a redirect into the dashboard.
    :rtype: Response
    """
    codec = get_codec()
    if codec.loads(request.cookies.get(codec.cookie_name)) is not None:
        return RedirectResponse("/dashboard", status_code=303)
    return _render_login(request, next_path=_safe_next(next_path))


@router.post("/login", response_class=HTMLResponse)
async def login_submit(
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Verify the submitted credentials and start a session.

    :param request: Form request with ``username``, ``password`` and ``next``.
    :param db: Request-scoped session.
    :returns: Redirect on success, re-rendered form on failure, ``429`` when throttled.
    :rtype: Response
    """
    form = await request.form()
    username = str(form.get("username", "")).strip()
    password = str(form.get("password", ""))
    next_path = _safe_next(str(form.get("next", "/dashboard")))
    client_host = request.client.host if request.client else "unknown"
    throttle_key = f"{username.lower()}|{client_host}"
    throttle = _login_throttle()

    if throttle.is_locked(throttle_key):
        logger.warning("Login throttled for %r from %s", username, client_host)
        page = _render_login(
            request,
            error=translate_text("Zbyt wiele prób logowania", _get_ui_language(request, db)),
            next_path=next_path,
            submitted_username=username,
            status_code=429,
        )
        page.headers["Retry-After"] = str(throttle.retry_after(throttle_key))
        return page

    user = UserRepository(db).get_by_username(username) if username else None
    if user is None or not user.is_active:
        burn_verification_time(password)
        valid = False
    else:
        valid = verify_password(password, user.password_hash)

    if not valid or user is None:
        attempts = throttle.record_failure(throttle_key)
        logger.warning(
            "Failed login for %r from %s (attempt %s)",
            username,
            client_host,
            attempts,
        )
        return _render_login(
            request,
            error=translate_text(
                "Nieprawidłowa nazwa użytkownika lub hasło",
                _get_ui_language(request, db),
            ),
            next_path=next_path,
            submitted_username=username,
            status_code=401,
        )

    throttle.reset(throttle_key)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        logger.info("Upgraded the password hash of %s", user.username)
    UserRepository(db).touch_last_login(user)
    db.commit()

    response = RedirectResponse(next_path, status_code=303)
    get_codec().set_cookie(response, str(user.id))
    logger.info("User %s signed in from %s", user.username, client_host)
    return response


@router.post("/logout", response_class=HTMLResponse)
async def logout(request: Request) -> Response:
    """Clear the session cookie and return to the login form.

    :param request: Incoming form request.
    :returns: Redirect to the login page with the cookie expired.
    :rtype: Response
    """
    response = RedirectResponse("/login", status_code=303)
    get_codec().clear_cookie(response)
    return response


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Render the dashboard page.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    from app.ui.templates import templates
    stats = await get_dashboard_stats(db)
    stats_dict = {
        'active_sources': stats.active_sources,
        'articles_24h': stats.articles_24h,
        'ai_tokens': stats.ai_tokens,
    }
    # Render template manually to avoid Jinja2 cache issues with unhashable context
    template = templates.get_template("dashboard.html")
    html = template.render(
        request=request,
        stats=stats_dict,
        lang=_get_ui_language(request, db),
        current_user=getattr(request.state, "user", None),
    )
    return HTMLResponse(content=html)


@router.get("/summaries", response_class=HTMLResponse)
async def summaries_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Render category summaries grouped by period.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    summaries = db.execute(
        select(CategorySummary).order_by(CategorySummary.created_at.desc())
    ).scalars().all()
    grouped = {}
    for summary in summaries:
        grouped.setdefault(summary.period, {"general": None, "categories": []})
        if summary.category_id is None:
            grouped[summary.period]["general"] = summary
        else:
            grouped[summary.period]["categories"].append(summary)
    return _render_template(
        "summaries.html",
        request,
        {"summaries": summaries, "summary_groups": grouped},
    )


@router.post("/settings/form", response_class=JSONResponse)
async def save_settings(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """Persist settings submitted from the settings form.

    :param request: Form request.
    :param db: Request-scoped session.
    :returns: JSON status payload.
    :rtype: JSONResponse
    :raises HTTPException: If submitted values are invalid.
    """
    form = await request.form()
    app_settings = get_settings()
    saved_settings = {
        item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()
    }
    recipient = str(form.get("report_recipient") or "").strip()

    def _submitted(name: str, fallback: str) -> str:
        if name in form:
            return str(form.get(name) or "").strip()
        return fallback

    email_use_tls_raw = form.get("email_use_tls")
    if email_use_tls_raw is None:
        email_use_tls = (
            saved_settings.get("email.use_tls") or str(app_settings.email.use_tls)
        ).lower()
    else:
        email_use_tls = (
            "true" if str(email_use_tls_raw).lower() in {"true", "on", "1"} else "false"
        )
    summary_enabled_raw = form.get("summary_schedule_enabled")
    if summary_enabled_raw is None:
        summary_enabled = saved_settings.get("summary.schedule.enabled", "false")
    else:
        summary_enabled = (
            "true" if str(summary_enabled_raw).lower() in {"true", "on", "1"} else "false"
        )
    values = {
        "ai.default_provider": str(
            form.get("default_provider")
            or saved_settings.get("ai.default_provider", app_settings.ai.default_provider)
        ),
        "ai.default_model": str(
            form.get("default_model")
            or saved_settings.get("ai.default_model", app_settings.ai.default_model)
        ),
        "ai.opencode_base_url": OPENCODE_BASE_URL,
        "ai.summary_language": str(
            form.get("model_language")
            or saved_settings.get("ai.summary_language", app_settings.ai.summary_language)
        ),
        "email.host": _submitted(
            "email_host", saved_settings.get("email.host") or app_settings.email.host,
        ),
        "email.port": _submitted(
            "email_port", saved_settings.get("email.port") or str(app_settings.email.port),
        ),
        "email.username": _submitted(
            "email_username",
            saved_settings.get("email.username") or app_settings.email.username,
        ),
        "email.password": str(form.get("email_password") or ""),
        "email.sender": _submitted(
            "email_sender", saved_settings.get("email.sender") or app_settings.email.sender,
        ),
        "email.use_tls": email_use_tls,
        "email.recipient": recipient or str(
            saved_settings.get("email.recipient") or app_settings.email.recipient
        ),
        "report.template": str(
            form.get("report_template")
            or saved_settings.get("report.template")
            or DEFAULT_TEMPLATE
        ),
        "summary.schedule.enabled": summary_enabled,
        "summary.schedule.period": _submitted(
            "summary_schedule_period",
            saved_settings.get("summary.schedule.period", "24h"),
        ) or "24h",
        "summary.schedule.interval_minutes": _submitted(
            "summary_schedule_interval_minutes",
            saved_settings.get("summary.schedule.interval_minutes", "1440"),
        ) or "1440",
        "scraper.default_fetch_interval_minutes": str(
            form.get("fetch_interval_minutes") or saved_settings.get(
                "scraper.default_fetch_interval_minutes",
                app_settings.scraper.default_fetch_interval_minutes,
            )
        ),
        "scraper.user_agent": str(
            form.get("user_agent") or saved_settings.get(
                "scraper.user_agent", app_settings.scraper.user_agent,
            )
        ).strip(),
    }
    if values["ai.summary_language"] not in {"en", "pl", "zh"}:
        raise HTTPException(status_code=422, detail="Nieobsługiwany język")
    if values["report.template"] not in TEMPLATE_SLUGS:
        raise HTTPException(status_code=422, detail="Nieobsługiwany szablon raportu")

    from app.ai.providers import provider_is_configured

    provider_changed = values["ai.default_provider"] != saved_settings.get(
        "ai.default_provider", app_settings.ai.default_provider,
    )
    model_changed = values["ai.default_model"] != saved_settings.get(
        "ai.default_model", app_settings.ai.default_model,
    )
    if (provider_changed or model_changed) and not provider_is_configured(
        values["ai.default_provider"], app_settings,
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Brak klucza API dla dostawcy {values['ai.default_provider']}: "
                "skonfiguruj zmienną środowiskową i zapisz ponownie"
            ),
        )
    try:
        fetch_interval = int(values["scraper.default_fetch_interval_minutes"])
    except ValueError:
        raise HTTPException(status_code=422, detail="Interwał pobierania musi być liczbą") from None
    if not 1 <= fetch_interval <= 10080:
        raise HTTPException(
            status_code=422, detail="Interwał pobierania musi mieścić się w 1-10080 minut",
        )
    values["scraper.default_fetch_interval_minutes"] = str(fetch_interval)
    if not values["scraper.user_agent"]:
        raise HTTPException(status_code=422, detail="User-Agent nie może być pusty")

    summary_interval = int(values["summary.schedule.interval_minutes"])
    if summary_interval < 15:
        raise HTTPException(status_code=422, detail="Interwał podsumowań musi wynosić co najmniej 15 minut")
    if recipient and (not values["email.host"] or not values["email.sender"]):
        raise HTTPException(status_code=422, detail="Dla raportów wymagane są host SMTP i nadawca")
    previous_summary_enabled = (
        db.get(AppSetting, "summary.schedule.enabled").value
        if db.get(AppSetting, "summary.schedule.enabled")
        else "false"
    )
    previous_summary_period = (
        db.get(AppSetting, "summary.schedule.period").value
        if db.get(AppSetting, "summary.schedule.period")
        else "24h"
    )
    previous_summary_interval = (
        db.get(AppSetting, "summary.schedule.interval_minutes").value
        if db.get(AppSetting, "summary.schedule.interval_minutes")
        else "1440"
    )
    for key, value in values.items():
        if key == "email.password" and not value:
            continue
        setting = db.get(AppSetting, key)
        if setting:
            setting.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    schedule_changed = (
        previous_summary_enabled != values["summary.schedule.enabled"]
        or previous_summary_period != values["summary.schedule.period"]
        or previous_summary_interval != values["summary.schedule.interval_minutes"]
    )
    if values["summary.schedule.enabled"] == "true" and (
        schedule_changed or not db.get(AppSetting, "summary.schedule.next_run_at")
    ):
        next_run = db.get(AppSetting, "summary.schedule.next_run_at")
        next_run_at = (datetime.now(UTC) + timedelta(minutes=summary_interval)).isoformat()
        if next_run:
            next_run.value = next_run_at
        else:
            db.add(AppSetting(
                key="summary.schedule.next_run_at",
                value=next_run_at,
            ))
    if recipient:
        current_schedule = db.execute(
            select(ReportSchedule).limit(1),
        ).scalar_one_or_none()
        report_period = _submitted(
            "report_period",
            current_schedule.period if current_schedule else "24h",
        ) or "24h"
        report_enabled_raw = form.get("report_enabled")
        if report_enabled_raw is None:
            report_enabled = bool(current_schedule.enabled) if current_schedule else False
        else:
            report_enabled = str(report_enabled_raw).lower() in {"true", "on", "1"}
        raw_times = [
            str(value).strip()
            for value in form.getlist("report_times")
            if str(value).strip()
        ]
        report_timezone = app_settings.report.timezone
        now = datetime.now(UTC)
        if raw_times:
            times: list[str] = []
            for value in raw_times:
                try:
                    parse_report_time(value)
                except ValueError:
                    raise HTTPException(
                        status_code=422, detail="Nieprawidłowa godzina raportu",
                    ) from None
                times.append(value)
            if len(set(times)) != len(times):
                raise HTTPException(
                    status_code=422, detail="Godziny raportów muszą być unikalne",
                )
            schedules = db.execute(select(ReportSchedule)).scalars().all()
            by_time = {
                format_report_time(item.next_send_at, report_timezone): item
                for item in schedules
            }
            for value in times:
                next_send_at = next_daily_send_at(value, report_timezone, now)
                schedule = by_time.pop(value, None)
                if schedule is not None:
                    schedule.recipient = recipient
                    schedule.period = report_period
                    schedule.interval_minutes = 1440
                    schedule.enabled = report_enabled
                    schedule.next_send_at = next_send_at
                else:
                    db.add(ReportSchedule(
                        recipient=recipient,
                        period=report_period,
                        interval_minutes=1440,
                        enabled=report_enabled,
                        next_send_at=next_send_at,
                    ))
            for extra in by_time.values():
                db.delete(extra)
        else:
            interval = int(form.get("report_interval_minutes") or 1440)
            if interval < 15:
                raise HTTPException(
                    status_code=422,
                    detail="Interwał raportu musi wynosić co najmniej 15 minut",
                )
            schedule = current_schedule
            if not schedule:
                schedule = ReportSchedule(
                    recipient=recipient, period=report_period,
                    interval_minutes=interval, enabled=report_enabled,
                    next_send_at=now + timedelta(minutes=interval),
                )
                db.add(schedule)
            else:
                schedule.recipient = recipient
                schedule.period = report_period
                schedule.interval_minutes = interval
                schedule.enabled = report_enabled
    db.commit()
    logger.info(
        "Settings saved (provider=%s, model=%s, language=%s)",
        values["ai.default_provider"],
        values["ai.default_model"],
        values["ai.summary_language"],
    )
    return {
        "success": True,
        "message": translate_text("Ustawienia zapisane", _get_ui_language(request, db)),
        "settings": {
            "default_provider": values["ai.default_provider"],
            "default_model": values["ai.default_model"],
            "summary_language": values["ai.summary_language"],
        },
    }


@router.post("/settings/provider", response_class=JSONResponse)
async def save_provider_settings(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """Persist provider, model and summary language.

    :param request: Form request.
    :param db: Request-scoped session.
    :returns: JSON status payload.
    :rtype: JSONResponse
    :raises HTTPException: If the provider is unsupported, the model is empty,
        the language is unsupported or the provider has no API key.
    """
    form = await request.form()
    provider = str(form.get("provider") or "").strip()
    model = str(form.get("model") or "").strip()
    language = str(form.get("language") or "").strip()

    if provider not in {"openai", "anthropic", "opencode"}:
        raise HTTPException(status_code=422, detail="Nieobsługiwany dostawca AI")
    if not model:
        raise HTTPException(status_code=422, detail="Model AI jest wymagany")
    if language not in {"en", "pl", "zh"}:
        raise HTTPException(status_code=422, detail="Nieobsługiwany język")

    from app.ai.providers import provider_is_configured

    if not provider_is_configured(provider, get_settings()):
        logger.warning("Rejected AI provider %s: API key is not configured", provider)
        raise HTTPException(
            status_code=422,
            detail=(
                f"Brak klucza API dla dostawcy {provider}: "
                "skonfiguruj zmienną środowiskową i zapisz ponownie"
            ),
        )

    for key, value in {
        "ai.default_provider": provider,
        "ai.default_model": model,
        "ai.summary_language": language,
    }.items():
        setting = db.get(AppSetting, key)
        if setting:
            setting.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    db.commit()

    saved = {
        item.key: item.value
        for item in db.execute(
            select(AppSetting).where(
                AppSetting.key.in_(
                    ["ai.default_provider", "ai.default_model", "ai.summary_language"],
                ),
            ),
        ).scalars()
    }
    verified = (
        saved.get("ai.default_provider") == provider
        and saved.get("ai.default_model") == model
        and saved.get("ai.summary_language") == language
    )
    if not verified:
        logger.error("AI provider settings did not persist (provider=%s)", provider)
        raise HTTPException(status_code=500, detail="Nie udało się potwierdzić zapisu ustawień AI")

    logger.info("AI provider saved (provider=%s, model=%s, language=%s)", provider, model, language)

    return {
        "success": True,
        "verified": True,
        "message": translate_text(
            "Dostawca i język zostały zapisane i potwierdzone",
            _get_ui_language(request, db),
        ),
        "settings": {"provider": provider, "model": model, "language": language},
    }


@router.post("/settings/language", response_class=JSONResponse)
async def save_language(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    """Persist the UI language from the language cookie.

    :param request: Incoming request carrying the cookie.
    :param db: Request-scoped session.
    :returns: JSON status payload.
    :rtype: JSONResponse
    :raises HTTPException: If the language is unsupported.
    """
    language = request.cookies.get("agent-news-language", "en")
    if language not in {"en", "pl", "zh"}:
        raise HTTPException(status_code=422, detail="Nieobsługiwany język")
    setting = db.get(AppSetting, "ui.language")
    if setting:
        setting.value = language
    else:
        db.add(AppSetting(key="ui.language", value=language))
    db.commit()
    return {"success": True, "language": language}


@router.get("/dashboard/partial", response_class=HTMLResponse)
async def dashboard_partial(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Render the dashboard statistics partial.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    stats = await get_dashboard_stats(db)
    return _render_template("partials/dashboard_stats.html", request, {"stats": stats})



def _load_alerts(
    db: Session,
    status: str | None = None,
    severity: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Alert], int]:
    """Return one page of alerts for the UI, newest unresolved first.

    :param db: Request-scoped session.
    :param status: Optional ``unresolved`` or ``resolved`` filter.
    :param severity: Optional severity filter.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :returns: Page items and the total count.
    :rtype: tuple[list[Alert], int]
    """
    stmt = (
        select(Alert)
        .options(selectinload(Alert.source))
        .order_by(Alert.is_resolved.asc(), Alert.created_at.desc())
    )
    if status == "unresolved":
        stmt = stmt.where(Alert.is_resolved.is_(False))
    elif status == "resolved":
        stmt = stmt.where(Alert.is_resolved.is_(True))
    if severity in {item.value for item in AlertSeverity}:
        stmt = stmt.where(Alert.severity == severity)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    items = list(db.execute(stmt.offset(offset).limit(limit)).scalars().all())
    return items, total


@router.get("/alerts", response_class=HTMLResponse)
async def alerts_page(
    request: Request,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render the alerts management page.

    :param request: Incoming request.
    :param status: Optional resolved-state filter.
    :param severity: Optional severity filter.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    alerts, total = _load_alerts(db, status, severity, limit=limit, offset=offset)
    logger.debug(
        "Rendered alerts page (status=%r, severity=%r, limit=%s, offset=%s, total=%s)",
        status,
        severity,
        limit,
        offset,
        total,
    )
    return _render_template(
        "alerts.html",
        request,
        {
            "_db": db,
            "alerts": alerts,
            "pagination": Pagination(total=total, limit=limit, offset=offset),
            "status": status or "",
            "severity": severity or "",
        },
    )


@router.get("/alerts/partial", response_class=HTMLResponse)
async def alerts_partial(
    request: Request,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render the alert table for HTMX swaps.

    :param request: Incoming request.
    :param status: Optional resolved-state filter.
    :param severity: Optional severity filter.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param db: Request-scoped session.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    alerts, total = _load_alerts(db, status, severity, limit=limit, offset=offset)
    logger.debug(
        "Rendered alerts table (status=%r, severity=%r, limit=%s, offset=%s, total=%s)",
        status,
        severity,
        limit,
        offset,
        total,
    )
    return _render_template(
        "partials/alerts_table.html",
        request,
        {
            "_db": db,
            "alerts": alerts,
            "pagination": Pagination(total=total, limit=limit, offset=offset),
            "status": status or "",
            "severity": severity or "",
        },
    )


@router.post("/alerts/{alert_id}/resolve", response_class=HTMLResponse)
async def resolve_alert_ui(
    alert_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Resolve an alert and return the refreshed table.

    :param alert_id: Alert identifier.
    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: Refreshed alert table with a toast trigger.
    :rtype: HTMLResponse
    """
    AlertService(db).resolve_alert(alert_id)
    alerts, total = _load_alerts(db)
    response = _render_template(
        "partials/alerts_table.html",
        request,
        {
            "_db": db,
            "alerts": alerts,
            "pagination": Pagination(total=total, limit=20, offset=0),
            "status": "",
            "severity": "",
        },
    )
    message = translate_text("Alert rozwiązany", _get_ui_language(request, db))
    response.headers["HX-Trigger"] = json.dumps(
        {"showToast": {"message": message, "type": "success"}}
    )
    return response


def _render_template(template_name: str, request: Request, context: dict) -> HTMLResponse:
    """Render a Jinja2 template with the resolved UI language.

    :param template_name: Template path relative to the templates directory.
    :param request: Incoming request.
    :param context: Template context; a ``_db`` key is consumed for language lookup.
    :returns: Rendered HTML response.
    :rtype: HTMLResponse
    """
    from app.ui.templates import templates
    template = templates.get_template(template_name)
    context.setdefault("current_user", getattr(request.state, "user", None))
    html = template.render(request=request, lang=_get_ui_language(request, context.pop("_db", None)), **context)
    return HTMLResponse(content=html)


def _get_ui_language(request: Request, db: Session | None) -> str:
    """Resolve the UI language from the cookie or the database.

    :param request: Incoming request.
    :param db: Optional session used for the persisted fallback.
    :returns: Language code, defaulting to ``en``.
    :rtype: str
    """
    value = request.cookies.get("agent-news-language")
    if value in {"en", "pl", "zh"}:
        return value
    if db is not None:
        setting = db.get(AppSetting, "ui.language")
        if setting and setting.value in {"en", "pl", "zh"}:
            return setting.value
    return "en"


async def _render_sources_list(
    request: Request,
    db: Session,
    *,
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    source_type: Optional[str] = None,
    status: Optional[str] = None,
) -> HTMLResponse:
    """Render the sources table partial.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param search: Optional name or URL fragment.
    :param source_type: Optional protocol filter.
    :param status: Optional status filter.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    source_type_enum = SourceType(source_type) if source_type else None
    status_enum = SourceStatus(status) if status else None
    sources, total = await get_sources_list(
        db, limit, offset, search, source_type_enum, status_enum
    )
    return _render_template("partials/sources_table.html", request, {
        "sources": [_serialize_source(s) for s in sources],
        "pagination": Pagination(total=total, limit=limit, offset=offset),
        "search": search or "",
        "source_type": source_type or "",
        "status": status or "",
    })


@router.get("/sources", response_class=HTMLResponse)
async def sources_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Render the sources management page.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    sources, total = await get_sources_list(db)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return _render_template("sources.html", request, {
        "sources": [_serialize_source(s) for s in sources],
        "categories": [_serialize_category(c) for c in categories],
        "pagination": Pagination(total=total, limit=20, offset=0),
        "search": "",
        "source_type": "",
        "status": "",
    })


@router.get("/sources/partial", response_class=HTMLResponse)
async def sources_partial(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: Optional[str] = None,
    source_type: Optional[str] = None,
    status: Optional[str] = None,
    action: Optional[str] = None,
    id: Optional[str] = None
) -> Response:
    """Render source table, modal or toggle actions for HTMX requests.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param search: Optional name or URL fragment.
    :param source_type: Optional protocol filter.
    :param status: Optional status filter.
    :param action: Optional action name such as ``create``, ``edit`` or ``toggle``.
    :param id: Source identifier for item actions.
    :returns: HTML fragment or JSON action result.
    :rtype: HTMLResponse
    """
    if action == "create":
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        from app.services.scraper_settings import get_scraper_defaults

        return _render_template("partials/modals.html", request, {
            "action": "create",
            "categories": [_serialize_category(c) for c in categories],
            "scraper_defaults": get_scraper_defaults(db),
        })

    if action == "edit" and id:
        source = SourceRepository(db).get(id)
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return _render_template("partials/modals.html", request, {
            "action": "edit",
            "source": _serialize_source(source) if source else None,
            "categories": [_serialize_category(c) for c in categories]
        })

    if action == "test" and id:
        source = SourceRepository(db).get(id)
        return _render_template("partials/modals.html", request, {
            "action": "test",
            "source": _serialize_source(source) if source else None
        })

    if action == "toggle" and id:
        SourceService(db).toggle_source(UUID(id))
        return await _render_sources_list(
            request, db, limit=limit, offset=offset,
            search=search, source_type=source_type, status=status,
        )

    if action == "fetch-all":
        from app.workers.tasks.fetch import fetch_all_active_sources
        fetch_all_active_sources.delay()
        return JSONResponse({"message": "Pobieranie wszystkich źródeł rozpoczęte"})

    return await _render_sources_list(
        request, db, limit=limit, offset=offset,
        search=search, source_type=source_type, status=status,
    )


@router.delete("/sources/partial", response_class=HTMLResponse)
async def sources_partial_delete(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: Optional[str] = None,
    source_type: Optional[str] = None,
    status: Optional[str] = None,
    id: Optional[str] = None,
) -> HTMLResponse:
    """Delete a source and re-render the sources table.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param search: Optional name or URL fragment.
    :param source_type: Optional protocol filter.
    :param status: Optional status filter.
    :param id: Source identifier.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    if id:
        SourceService(db).delete_source(UUID(id))
    return await _render_sources_list(
        request, db, limit=limit, offset=offset,
        search=search, source_type=source_type, status=status,
    )


def _hx_trigger_response(event: str, message: str, type_: str = "success") -> HTMLResponse:
    """Build an empty HTMX response that raises UI events.

    :param event: Custom event name emitted through ``HX-Trigger``.
    :param message: Toast message.
    :param type_: Toast severity.
    :returns: Empty HTML response with trigger headers.
    :rtype: HTMLResponse
    """
    import json

    resp = HTMLResponse("")
    resp.headers["HX-Trigger"] = json.dumps({
        event: {"message": message, "type": type_},
        "showToast": {"message": message, "type": type_},
    })
    return resp


def _form_json(value: Optional[str]) -> dict | None:
    """Parse an optional JSON object from a form field.

    :param value: Raw form value.
    :returns: Parsed dictionary or ``None`` when absent or invalid.
    :rtype: dict | None
    """
    import json

    if not value or not str(value).strip():
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _handle_form_error(event: str, db: Session, exc: Exception) -> HTMLResponse:
    """Roll back and turn expected form errors into a toast trigger.

    Unexpected exceptions are re-raised so they surface as server errors.

    :param event: HTMX event name emitted on failure.
    :param db: Session to roll back.
    :param exc: Exception raised while handling the form.
    :returns: Error toast response, or the original exception re-raised.
    :rtype: HTMLResponse
    """
    from pydantic import ValidationError
    from sqlalchemy.exc import IntegrityError

    from app.core.exceptions import AppException

    db.rollback()
    if isinstance(exc, AppException):
        return _hx_trigger_response(event, f"Błąd: {exc.message}", "error")
    if isinstance(exc, ValidationError):
        errors = exc.errors()
        msg = errors[0].get("msg", "nieprawidłowa wartość") if errors else "Błąd walidacji"
        return _hx_trigger_response(event, f"Błąd: {msg}", "error")
    if isinstance(exc, IntegrityError):
        return _hx_trigger_response(event, "Błąd: rekord o takich danych już istnieje", "error")
    if isinstance(exc, (ValueError, KeyError, LookupError)):
        return _hx_trigger_response(event, f"Błąd: {exc}", "error")
    raise exc


@router.post("/sources/form", response_class=HTMLResponse)
async def sources_form(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Create or update a source from form data.

    :param request: Form request.
    :param db: Request-scoped session.
    :returns: HTMX trigger response or an error toast.
    :rtype: HTMLResponse
    """
    from app.schemas.source import SourceCreate, SourceUpdate

    form = await request.form()
    try:
        data = dict(
            name=(form.get("name") or "").strip(),
            url=form.get("url"),
            source_type=form.get("source_type") or "rss",
            category=(form.get("category") or "").strip() or None,
            fetch_interval_minutes=int(form.get("fetch_interval_minutes") or 60),
            headers=_form_json(form.get("headers")),
            selectors=_form_json(form.get("selectors")),
        )
        service = SourceService(db)
        if form.get("action") == "edit" and form.get("id"):
            service.update_source(UUID(form["id"]), SourceUpdate(**data))
            message = "Źródło zaktualizowane"
        else:
            service.create_source(SourceCreate(**data))
            message = "Źródło dodane"
    except Exception as exc:  # noqa: BLE001
        return _handle_form_error("sourcesUpdated", db, exc)
    return _hx_trigger_response("sourcesUpdated", message)


@router.post("/sources/test", response_class=HTMLResponse)
async def sources_test(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Probe a source URL submitted from the UI.

    :param request: Form request.
    :param db: Request-scoped session.
    :returns: Rendered test-result partial.
    :rtype: HTMLResponse
    """
    from starlette.concurrency import run_in_threadpool

    from app.schemas.source import SourceTestRequest, SourceTestResult

    form = await request.form()
    try:
        test_request = SourceTestRequest(
            url=form.get("url"),
            source_type=form.get("source_type") or "rss",
            headers=_form_json(form.get("headers")),
        )
        result = await run_in_threadpool(SourceService(db).validate_source, test_request)
    except Exception as exc:  # noqa: BLE001
        result = SourceTestResult(success=False, error=str(exc))
    return _render_template("partials/source_test_result.html", request, {"result": result})


@router.post("/categories/form", response_class=HTMLResponse)
async def categories_form(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Create or update a category from form data.

    :param request: Form request.
    :param db: Request-scoped session.
    :returns: HTMX trigger response or an error toast.
    :rtype: HTMLResponse
    """
    from app.schemas.category import CategoryCreate, CategoryUpdate

    form = await request.form()
    try:
        keywords = [k.strip() for k in (form.get("keywords") or "").split(",") if k.strip()]
        data = dict(
            name=(form.get("name") or "").strip(),
            description=(form.get("description") or "").strip() or None,
            color=(form.get("color") or "").strip() or None,
            icon=(form.get("icon") or "").strip() or None,
            keywords=keywords,
            processing_priority=int(form.get("processing_priority") or 5),
            processing_interval_minutes=int(form.get("processing_interval_minutes") or 60),
        )
        service = CategoryService(db)
        if form.get("action") == "category_edit" and form.get("id"):
            data["is_active"] = bool(form.get("is_active"))
            service.update_category(UUID(form["id"]), CategoryUpdate(**data))
            message = "Kategoria zaktualizowana"
        else:
            service.create_category(CategoryCreate(**data))
            message = "Kategoria dodana"
    except Exception as exc:  # noqa: BLE001
        return _handle_form_error("categoriesUpdated", db, exc)
    return _hx_trigger_response("categoriesUpdated", message)


@router.post("/preferences/form", response_class=HTMLResponse)
async def preferences_form(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
) -> HTMLResponse:
    """Create a category preference for the current user.

    :param request: Form request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :returns: HTMX trigger response or an error toast.
    :rtype: HTMLResponse
    """
    from app.schemas.preference import UserPreferenceCreate

    form = await request.form()
    try:
        data = dict(
            category_id=UUID(form.get("category_id")),
            weight=float(form.get("weight") or 5),
        )
        UserPreferenceService(db).create_preference(user_id, UserPreferenceCreate(**data))
    except Exception as exc:  # noqa: BLE001
        return _handle_form_error("preferencesUpdated", db, exc)
    return _hx_trigger_response("preferencesUpdated", "Preferencja dodana")


@router.get("/articles", response_class=HTMLResponse)
async def articles_page(
    request: Request,
    preference: Optional[str] = None,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render the articles management page.

    :param request: Incoming request.
    :param preference: Optional preference tab filter.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    articles, total = await get_articles_list(db, preference=preference)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    preferred = {str(item) for item in preferred_category_ids(db)}
    return _render_template("articles.html", request, {
        "articles": [_serialize_article(a, preferred) for a in articles],
        "categories": [_serialize_category(c) for c in categories],
        "pagination": Pagination(total=total, limit=20, offset=0),
        "search": "",
        "category": "",
        "date_filter": "",
        "preference": preference or "",
    })


@router.get("/articles/partial", response_class=HTMLResponse)
async def articles_partial(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    search: Optional[str] = None,
    category: Optional[str] = None,
    date_filter: Optional[str] = None,
    preference: Optional[str] = None,
    action: Optional[str] = None
) -> Response:
    """Render the articles table or queue batch AI processing.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param limit: Maximum rows to render or process.
    :param offset: Number of rows to skip.
    :param search: Optional title fragment.
    :param category: Optional category identifier.
    :param date_filter: Optional day filter such as ``7d``.
    :param preference: Optional preference tab filter.
    :param action: Optional action name.
    :returns: HTML fragment or JSON action result.
    :rtype: HTMLResponse
    """
    if action == "ai-process-batch":
        from app.workers.tasks.ai import process_unprocessed_articles
        process_unprocessed_articles.delay(limit)
        from fastapi.responses import JSONResponse
        return JSONResponse({"message": f"Przetwarzanie batchowe rozpoczęte dla {limit} artykułów"})

    articles, total = await get_articles_list(
        db, limit, offset, search, category, date_filter, preference,
    )
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    preferred = {str(item) for item in preferred_category_ids(db)}

    pagination = Pagination(total=total, limit=limit, offset=offset)

    return _render_template("partials/articles_table.html", request, {
        "articles": [_serialize_article(a, preferred) for a in articles],
        "categories": [_serialize_category(c) for c in categories],
        "pagination": pagination,
        "search": search or "",
        "category": category or "",
        "date_filter": date_filter or "",
        "preference": preference or "",
    })


@router.delete("/articles/partial", response_class=HTMLResponse)
async def articles_partial_delete(
    db: Session = Depends(get_db),
    id: UUID = Query(...),
) -> HTMLResponse:
    """Delete an article and return an empty fragment.

    :param db: Request-scoped session.
    :param id: Article identifier.
    :returns: Empty response that removes the row.
    :rtype: HTMLResponse
    """
    from app.services.article_service import ArticleService

    ArticleService(db).delete_article(id)
    return HTMLResponse("")


@router.get("/articles/{article_id}", response_class=HTMLResponse)
async def article_detail_page(
    article_id: UUID, request: Request, db: Session = Depends(get_db)
) -> HTMLResponse:
    """Render one article's detail page.

    :param article_id: Article identifier.
    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    :raises HTTPException: If the article does not exist.
    """
    article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return _render_template("article_detail.html", request, {
        "article": _serialize_article(article),
    })


@router.post("/categories/seed", response_class=HTMLResponse)
async def categories_seed(
    request: Request,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Seed the default taxonomy and re-render the categories grid.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: Refreshed grid with a toast trigger.
    :rtype: HTMLResponse
    """
    seeded = CategoryService(db).seed_default_categories()
    logger.info("Default categories seeded (%s defaults ensured)", len(seeded))
    response = _render_categories_grid(request, db)
    # The grid is replaced in place, so only the toast event is needed; also
    # raising categoriesUpdated would make the grid fetch itself again.
    response.headers["HX-Trigger"] = json.dumps(
        {
            "showToast": {
                "message": translate_text(
                    "Domyślne kategorie zainicjowane", _get_ui_language(request, db),
                ),
                "type": "success",
            },
        },
    )
    return response


@router.post("/articles/{article_id}/process", response_class=HTMLResponse)
async def article_process(
    article_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Queue AI processing for one article and return a polling fragment.

    :param article_id: Article identifier.
    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: Polling fragment that reloads itself until the summary exists.
    :rtype: HTMLResponse
    :raises HTTPException: If the article does not exist.
    """
    article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    from app.workers.tasks.ai import process_article

    process_article.delay(str(article.id), force=True)
    logger.info("Queued article %s for AI processing", article.id)
    return _render_template("partials/article_summary.html", request, {
        "article": _serialize_article(article),
        "key_points": [],
    })


@router.get("/articles/{article_id}/summary", response_class=HTMLResponse)
async def article_summary(
    article_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render an article summary, or keep polling while it is generated.

    :param article_id: Article identifier.
    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: Summary fragment or a polling placeholder.
    :rtype: HTMLResponse
    :raises HTTPException: If the article does not exist.
    """
    article = db.execute(select(Article).where(Article.id == article_id)).scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    summary = db.execute(
        select(Summary)
        .where(Summary.article_id == str(article.id))
        .order_by(Summary.created_at.desc()),
    ).scalars().first()
    logger.debug(
        "Summary poll for article %s: %s",
        article.id,
        "ready" if summary else "pending",
    )
    return _render_template("partials/article_summary.html", request, {
        "article": _serialize_article(article),
        "key_points": (summary.key_points if summary else []) or [],
    })


def _render_categories_grid(request: Request, db: Session) -> HTMLResponse:
    """Render the categories grid partial.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    categories = db.execute(select(Category).order_by(Category.name)).scalars().all()
    return _render_template("partials/categories_grid.html", request, {
        "categories": [_serialize_category(c) for c in categories]
    })


@router.get("/categories", response_class=HTMLResponse)
async def categories_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    """Render the categories management page.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    categories = db.execute(select(Category).order_by(Category.name)).scalars().all()
    return _render_template("categories.html", request, {
        "categories": [_serialize_category(c) for c in categories]
    })


@router.get("/categories/partial", response_class=HTMLResponse)
async def categories_partial(
    request: Request,
    db: Session = Depends(get_db),
    action: Optional[str] = None,
    id: Optional[str] = None
) -> HTMLResponse:
    """Render category modals, toggle activity or the grid.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param action: Optional action name.
    :param id: Category identifier for item actions.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    if action == "category_create":
        return _render_template("partials/modals.html", request, {
            "action": "category_create"
        })

    if action == "category_edit" and id:
        category = db.execute(select(Category).where(Category.id == id)).scalar_one_or_none()
        return _render_template("partials/modals.html", request, {
            "action": "category_edit",
            "category": _serialize_category(category) if category else None
        })

    if action == "toggle" and id:
        category = db.execute(select(Category).where(Category.id == id)).scalar_one_or_none()
        if category:
            category.is_active = not category.is_active
            db.commit()
        return _render_categories_grid(request, db)

    return _render_categories_grid(request, db)


@router.delete("/categories/partial", response_class=HTMLResponse)
async def categories_partial_delete(
    request: Request,
    db: Session = Depends(get_db),
    id: Optional[str] = None,
) -> HTMLResponse:
    """Delete a category and re-render the categories grid.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param id: Category identifier.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    if id:
        CategoryService(db).delete_category(UUID(id))
    return _render_categories_grid(request, db)


async def _render_preferences_grid(request: Request, db: Session, user_id: str) -> HTMLResponse:
    """Render the preferences grid partial.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    preferences = await get_user_preferences(db, user_id)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
    return _render_template("partials/preferences_grid.html", request, {
        "preferences": preferences,
        "categories": [_serialize_category(c) for c in categories],
    })


@router.delete("/preferences/partial", response_class=HTMLResponse)
async def preferences_partial_delete(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    id: Optional[str] = None,
) -> HTMLResponse:
    """Delete a preference and re-render the preferences grid.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param id: Category identifier of the preference.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    if id:
        UserPreferenceService(db).delete_preference(user_id, UUID(id))
    return await _render_preferences_grid(request, db, user_id)


@router.get("/preferences", response_class=HTMLResponse)
async def preferences_page(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
) -> HTMLResponse:
    """Render the preferences management page.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    preferences = await get_user_preferences(db, user_id)
    return _render_template("preferences.html", request, {
        "preferences": preferences
    })


@router.get("/preferences/partial", response_class=HTMLResponse)
async def preferences_partial(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    action: Optional[str] = None
) -> HTMLResponse:
    """Render the preference creation modal or the preferences grid.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param action: Optional action name.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    if action == "preference_create":
        categories = db.execute(select(Category).where(Category.is_active)).scalars().all()
        return _render_template("partials/modals.html", request, {
            "action": "preference_create",
            "categories": [_serialize_category(c) for c in categories]
        })

    return await _render_preferences_grid(request, db, user_id)


@router.get("/feed", response_class=HTMLResponse)
async def feed_page(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
) -> HTMLResponse:
    """Render the personalized feed page.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    from app.services.article_service import ArticleService

    service = ArticleService(db)
    items, total = service.get_feed_articles(user_id, limit=20, offset=0)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()

    return _render_template("feed.html", request, {
        "articles": [_serialize_article(a) for a in items],
        "categories": [_serialize_category(c) for c in categories],
        "pagination": Pagination(total=total, limit=20, offset=0)
    })


@router.get("/feed/partial", response_class=HTMLResponse)
async def feed_partial(
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category: Optional[str] = None,
    refresh: bool = False
) -> HTMLResponse:
    """Render one page of feed articles.

    :param request: Incoming request.
    :param db: Request-scoped session.
    :param user_id: User identifier resolved from ``X-User-ID``.
    :param limit: Maximum rows to render.
    :param offset: Number of rows to skip.
    :param category: Optional category identifier.
    :param refresh: Whether the request is a manual refresh.
    :returns: HTML fragment.
    :rtype: HTMLResponse
    """
    from app.services.article_service import ArticleService

    service = ArticleService(db)
    items, total = service.get_feed_articles(user_id, limit=limit, offset=offset, category_id=category)
    if refresh:
        logger.debug("Feed refreshed manually for user %s", user_id)
    categories = db.execute(select(Category).where(Category.is_active)).scalars().all()

    return _render_template("partials/feed_articles.html", request, {
        "articles": [_serialize_article(a) for a in items],
        "categories": [_serialize_category(c) for c in categories],
        "pagination": Pagination(total=total, limit=limit, offset=offset)
    })


def _password_status(pwd: str | None, language: str) -> dict | None:
    """Map the ``pwd`` query value to an alert for the password form.

    :param pwd: Outcome code from the redirect.
    :param language: UI language for the message.
    :returns: ``{"ok": bool, "message": str}`` or ``None``.
    :rtype: dict | None
    """
    messages = {
        "changed": (True, "Hasło zostało zmienione"),
        "wrong": (False, "Obecne hasło jest nieprawidłowe"),
        "mismatch": (False, "Nowe hasła nie są identyczne"),
        "weak": (False, "Nowe hasło musi mieć co najmniej 12 znaków"),
    }
    if pwd not in messages:
        return None
    ok, source = messages[pwd]
    return {"ok": ok, "message": translate_text(source, language)}


@router.post("/settings/password", response_class=HTMLResponse)
async def change_password(
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    """Change the password of the signed-in operator.

    The outcome is reported through the ``pwd`` query parameter so the form
    can be re-rendered without keeping the submitted secrets in the page.

    :param request: Form request with the current and new password.
    :param db: Request-scoped session.
    :returns: Redirect back to the settings page with the outcome.
    :rtype: Response
    """
    form = await request.form()
    current = str(form.get("current_password", ""))
    new = str(form.get("new_password", ""))
    repeated = str(form.get("repeat_password", ""))
    user = db.get(User, request.state.user.id)

    if user is None or not verify_password(current, user.password_hash):
        logger.warning("Rejected password change: current password mismatch")
        return RedirectResponse("/settings?pwd=wrong", status_code=303)
    if new != repeated:
        return RedirectResponse("/settings?pwd=mismatch", status_code=303)
    try:
        validate_password_strength(new)
    except WeakPasswordError:
        return RedirectResponse("/settings?pwd=weak", status_code=303)

    user.password_hash = hash_password(new)
    db.commit()
    logger.info("User %s changed the password", user.username)
    return RedirectResponse("/settings?pwd=changed", status_code=303)


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(
    request: Request,
    pwd: str | None = None,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render the settings page with environment and database values.

    :param request: Incoming request.
    :param pwd: Outcome of the last password change, when present.
    :param db: Request-scoped session.
    :returns: HTML page.
    :rtype: HTMLResponse
    """
    from app.config import get_settings
    from app.ui.templates import templates
    settings = get_settings()
    saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
    for key, value in {
        "email.host": settings.email.host,
        "email.port": str(settings.email.port),
        "email.username": settings.email.username,
        "email.sender": settings.email.sender,
        "email.recipient": settings.email.recipient,
        "email.use_tls": "true" if settings.email.use_tls else "false",
    }.items():
        saved.setdefault(key, value)
    schedules = db.execute(
        select(ReportSchedule).order_by(ReportSchedule.next_send_at),
    ).scalars().all()
    schedule = schedules[0] if schedules else None
    report_timezone = settings.report.timezone
    report_times = [
        format_report_time(item.next_send_at, report_timezone) for item in schedules
    ]
    report_times.sort()
    if not report_times:
        report_times = ["08:00"]
    report_enabled = any(item.enabled for item in schedules)
    selected_template = saved.get("report.template") or DEFAULT_TEMPLATE
    if selected_template not in TEMPLATE_SLUGS:
        selected_template = DEFAULT_TEMPLATE
    selected_template_name = next(
        (item.name for item in TEMPLATES if item.slug == selected_template),
        DEFAULT_TEMPLATE,
    )
    from app.services.scraper_settings import get_scraper_defaults

    scraper_defaults = get_scraper_defaults(db)
    # Render template manually to avoid Jinja2 cache issues with unhashable context
    template = templates.get_template("settings.html")
    html = template.render(
        request=request,
        settings=settings,
        saved=saved,
        schedule=schedule,
        schedules=schedules,
        report_times=report_times,
        report_timezone=report_timezone,
        report_enabled=report_enabled,
        report_templates=TEMPLATES,
        selected_template=selected_template,
        selected_template_name=selected_template_name,
        opencode_base_url=OPENCODE_BASE_URL,
        scraper_defaults=scraper_defaults,
        password_status=_password_status(pwd, _get_ui_language(request, db)),
        lang=_get_ui_language(request, db),
        current_user=getattr(request.state, "user", None),
    )
    return HTMLResponse(content=html)


@router.get("/settings/report-template/{slug}", response_class=HTMLResponse)
async def report_template_preview(
    slug: str,
    period: str = Query("24h", pattern="^(24h|7d)$"),
    personalized: bool = Query(False),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Render one report layout as a live preview.

    :param slug: Template slug from the settings picker.
    :param period: Summary window, ``24h`` or ``7d``.
    :param personalized: Preview the preference-filtered variant.
    :param db: Request-scoped session.
    :returns: Standalone HTML document for the preview iframe.
    :rtype: HTMLResponse
    :raises HTTPException: If the template slug is unknown.
    """
    if slug not in TEMPLATE_SLUGS:
        raise HTTPException(status_code=404, detail="Nieznany szablon raportu")
    settings = get_settings()
    saved = {item.key: item.value for item in db.execute(select(AppSetting)).scalars().all()}
    summaries = db.execute(
        select(CategorySummary).where(CategorySummary.period == period),
    ).scalars().all()
    context = build_report_context(
        summaries,
        period,
        language=saved.get("ai.summary_language", settings.ai.summary_language),
        preferences=category_preference_weights(db),
        personalized=personalized,
    )
    html_page = render_report_html(
        context,
        slug,
        font_prefix="/static/fonts/",
        print_mode=False,
    )
    return HTMLResponse(content=html_page)


async def get_dashboard_stats(db: Session) -> DashboardStats:
    """Collect dashboard counters for the last 24 hours.

    :param db: Request-scoped session.
    :returns: Counters for the overview tiles.
    :rtype: DashboardStats
    """
    sources_count = db.execute(
        select(func.count(Source.id)).where(Source.status == SourceStatus.ACTIVE),
    ).scalar()
    articles_24h = db.execute(
        select(func.count(Article.id)).where(
            Article.fetched_at >= datetime.now(UTC) - timedelta(days=1),
        ),
    ).scalar()
    return DashboardStats(
        active_sources=sources_count,
        articles_24h=articles_24h,
        ai_tokens=0,
    )


async def get_sources_list(
    db: Session,
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    source_type: Optional[SourceType] = None,
    status: Optional[SourceStatus] = None
) -> tuple[list[Source], int]:
    """Return one page of sources for the UI.

    :param db: Request-scoped session.
    :param limit: Maximum rows to return.
    :param offset: Number of rows to skip.
    :param search: Optional name or URL fragment.
    :param source_type: Optional protocol filter.
    :param status: Optional status filter.
    :returns: Tuple ``(items, total)``.
    :rtype: tuple[list[Source], int]
    """
    repo = SourceRepository(db)
    return repo.list_with_filters(
        offset=offset,
        limit=limit,
        search=search,
        source_type=source_type,
        status=status,
    )


async def get_articles_list(
    db: Session,
    limit: int = 20,
    offset: int = 0,
    search: Optional[str] = None,
    category: Optional[str] = None,
    date_filter: Optional[str] = None,
    preference: Optional[str] = None,
) -> tuple[list[Article], int]:
    """Return one page of articles with UI filters.

    :param db: Request-scoped session.
    :param limit: Maximum rows to return.
    :param offset: Number of rows to skip.
    :param search: Optional title fragment.
    :param category: Optional category identifier.
    :param date_filter: Optional day filter such as ``7d``.
    :param preference: Optional preference tab filter.
    :returns: Tuple ``(items, total)``.
    :rtype: tuple[list[Article], int]
    :raises HTTPException: If a filter value is malformed.
    """
    from app.services.article_service import ArticleService

    try:
        return ArticleService(db).list_articles(
            limit=limit,
            offset=offset,
            search=search,
            category=category,
            date_filter=date_filter,
            preference_filter=preference,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _serialize_source(source: Source) -> dict:
    """Convert a source into a template-friendly dictionary.

    :param source: Source instance.
    :returns: Serialized fields.
    :rtype: dict
    """
    return {
        "id": source.id,
        "name": source.name,
        "url": source.url,
        "source_type": source.source_type.value if hasattr(source.source_type, 'value') else source.source_type,
        "category": source.category,
        "status": source.status.value if hasattr(source.status, 'value') else source.status,
        "fetch_interval_minutes": source.fetch_interval_minutes,
        "last_fetched_at": source.last_fetched_at,
        "last_success_at": source.last_success_at,
        "last_error": source.last_error,
        "consecutive_failures": source.consecutive_failures,
        "max_failures_before_alert": source.max_failures_before_alert,
        "headers": source.headers,
        "selectors": source.selectors,
        "created_at": source.created_at,
        "updated_at": source.updated_at,
    }

def _serialize_category(category: Category) -> dict:
    """Convert a category into a template-friendly dictionary.

    :param category: Category instance.
    :returns: Serialized fields.
    :rtype: dict
    """
    return {
        "id": category.id,
        "name": category.name,
        "description": category.description,
        "keywords": category.keywords or [],
        "color": category.color,
        "icon": category.icon,
        "is_active": category.is_active,
        "processing_interval_minutes": category.processing_interval_minutes,
        "processing_priority": category.processing_priority,
        "created_at": category.created_at,
        "updated_at": category.updated_at,
    }

def _serialize_article(
    article: Article,
    preferred_ids: set[str] | None = None,
) -> dict:
    """Convert an article into a template-friendly dictionary.

    :param article: Article instance.
    :param preferred_ids: Category identifiers from user preferences; ``None``
        skips the preference-based processing state.
    :returns: Serialized fields including the latest summary and categories.
    :rtype: dict
    """
    latest_summary = article.summaries.order_by(Summary.created_at.desc()).first()
    categories = [
        {
            "id": ac.category.id,
            "name": ac.category.name,
            "color": ac.category.color,
            "icon": ac.category.icon,
            "is_active": ac.category.is_active,
        }
        for ac in article.categories
        if ac.category
    ]
    category_ids = {str(category["id"]) for category in categories}
    if article.summary:
        ai_state = "done"
    elif not categories or article.ai_classified_at is None:
        ai_state = "pending"
    elif preferred_ids and not category_ids & preferred_ids:
        ai_state = "skipped"
    else:
        ai_state = "pending"
    return {
        "id": article.id,
        "source_id": article.source_id,
        "source_name": article.source.name if article.source else None,
        "title": article.title,
        "url": article.url,
        "content": article.content,
        "summary": article.summary,
        "key_points": (latest_summary.key_points if latest_summary else []) or [],
        "sentiment": latest_summary.sentiment if latest_summary else None,
        "author": article.author,
        "published_at": article.published_at,
        "fetched_at": article.fetched_at,
        "language": article.language,
        "word_count": article.word_count,
        "raw_html": article.raw_html,
        "article_meta": article.article_meta,
        "categories": categories,
        "ai_state": ai_state,
        "created_at": article.created_at,
        "updated_at": article.updated_at,
    }

def _serialize_preference(pref: UserPreference) -> dict:
    """Convert a preference into a template-friendly dictionary.

    :param pref: Preference instance.
    :returns: Serialized fields.
    :rtype: dict
    """
    return {
        "id": pref.id,
        "user_id": pref.user_id,
        "category_id": pref.category_id,
        "weight": pref.weight,
        "category": _serialize_category(pref.category) if pref.category else None,
        "created_at": pref.created_at,
        "updated_at": pref.updated_at,
    }


async def get_user_preferences(db: Session, user_id: str) -> list[dict]:
    """Return serialized preferences for one user.

    :param db: Request-scoped session.
    :param user_id: User identifier.
    :returns: Serialized preference rows.
    :rtype: list[dict]
    """
    prefs = db.execute(
        select(UserPreference).where(UserPreference.user_id == user_id)
    ).scalars().all()

    # Load category relationships
    for pref in prefs:
        pref.category = db.execute(select(Category).where(Category.id == pref.category_id)).scalar_one_or_none()

    return [_serialize_preference(p) for p in prefs]
