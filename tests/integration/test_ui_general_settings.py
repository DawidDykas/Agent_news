"""General scraper settings are stored, rendered and consumed."""

import uuid
from urllib.parse import urlencode

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from app.db.models import AppSetting, ReportSchedule
from app.main import app
from app.services.report_schedule import format_report_time
from app.services.scraper_settings import get_scraper_defaults
from app.ui.csrf import COOKIE_NAME

KEYS = ("scraper.default_fetch_interval_minutes", "scraper.user_agent")


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
        yield http_client


@pytest.fixture
def clean_scraper_settings(db_engine):
    session = sessionmaker(bind=db_engine)()
    previous = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.in_(KEYS)),
        ).scalars()
    }
    session.execute(delete(AppSetting).where(AppSetting.key.in_(KEYS)))
    session.commit()
    session.close()
    yield
    session = sessionmaker(bind=db_engine)()
    session.execute(delete(AppSetting).where(AppSetting.key.in_(KEYS)))
    for key, value in previous.items():
        session.add(AppSetting(key=key, value=value))
    session.commit()
    session.close()


async def _csrf_header(client: AsyncClient) -> dict[str, str]:
    await client.get("/dashboard")
    return {"X-CSRF-Token": client.cookies[COOKIE_NAME]}


async def test_general_settings_round_trip(
    client, db_engine, clean_scraper_settings,
) -> None:
    user_agent = f"AgentNews-test/{uuid.uuid4().hex[:6]}"

    response = await client.post(
        "/settings/form",
        data={
            "fetch_interval_minutes": "45",
            "user_agent": user_agent,
            "report_recipient": "",
        },
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    stored = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.in_(KEYS)),
        ).scalars()
    }
    assert stored["scraper.default_fetch_interval_minutes"] == "45"
    assert stored["scraper.user_agent"] == user_agent
    defaults = get_scraper_defaults(session)
    session.close()
    assert defaults.fetch_interval_minutes == 45
    assert defaults.user_agent == user_agent

    page = await client.get("/settings")
    assert 'value="45"' in page.text
    assert user_agent in page.text


async def test_invalid_interval_is_rejected(
    client, clean_scraper_settings,
) -> None:
    response = await client.post(
        "/settings/form",
        data={"fetch_interval_minutes": "0", "user_agent": "AgentNews/1.0"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 422
    assert "Interwał pobierania" in response.json()["detail"]


async def test_saving_the_form_keeps_the_selected_provider(
    client, db_engine, clean_scraper_settings,
) -> None:
    """The general form must not fall back to openai/gpt-4o when it omits AI fields."""
    session = sessionmaker(bind=db_engine)()
    before = {
        key: (session.get(AppSetting, key).value if session.get(AppSetting, key) else None)
        for key in ("ai.default_provider", "ai.default_model")
    }
    session.close()

    response = await client.post(
        "/settings/form",
        data={"fetch_interval_minutes": "60", "user_agent": "AgentNews/1.0"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    after = {
        key: (session.get(AppSetting, key).value if session.get(AppSetting, key) else None)
        for key in before
    }
    session.close()
    assert after == before


@pytest.fixture
def clean_email_settings(db_engine):
    """Snapshot and restore every ``email.*`` row touched by the settings form."""
    session = sessionmaker(bind=db_engine)()
    previous = {
        row.key: row.value
        for row in session.execute(
            select(AppSetting).where(AppSetting.key.like("email.%")),
        ).scalars()
    }
    session.close()
    yield
    session = sessionmaker(bind=db_engine)()
    session.execute(delete(AppSetting).where(AppSetting.key.like("email.%")))
    for key, value in previous.items():
        session.add(AppSetting(key=key, value=value))
    session.commit()
    session.close()


async def test_email_use_tls_checkbox_round_trip(
    client, db_engine, clean_email_settings, clean_report_schedule, clean_scraper_settings,
) -> None:
    """The SMTP TLS checkbox must persist ``true`` and ``false``."""
    payload = {
        "email_host": "smtp.gmail.com",
        "email_port": "587",
        "email_username": "sender@example.com",
        "email_password": "",
        "email_sender": "sender@example.com",
        "report_recipient": "receiver@example.com",
        "fetch_interval_minutes": "60",
        "user_agent": "AgentNews/1.0",
    }

    response = await client.post(
        "/settings/form",
        data={**payload, "email_use_tls": "true"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    assert session.get(AppSetting, "email.use_tls").value == "true"
    session.close()

    page = await client.get("/settings")
    assert 'id="email-use-tls" type="checkbox" checked' in page.text

    response = await client.post(
        "/settings/form",
        data={**payload, "email_use_tls": "false"},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    assert session.get(AppSetting, "email.use_tls").value == "false"
    session.close()

    page = await client.get("/settings")
    assert 'id="email-use-tls" type="checkbox" checked' not in page.text


@pytest.fixture
def clean_report_schedule(db_engine):
    """Snapshot and restore every report schedule row."""
    session = sessionmaker(bind=db_engine)()
    previous = [
        {
            "id": row.id,
            "recipient": row.recipient,
            "period": row.period,
            "interval_minutes": row.interval_minutes,
            "enabled": row.enabled,
            "next_send_at": row.next_send_at,
        }
        for row in session.execute(select(ReportSchedule)).scalars().all()
    ]
    session.close()
    yield
    session = sessionmaker(bind=db_engine)()
    for row in session.execute(select(ReportSchedule)).scalars().all():
        session.delete(row)
    session.flush()
    for item in previous:
        session.add(ReportSchedule(**item))
    session.commit()
    session.close()


@pytest.fixture
def clean_report_template(db_engine):
    """Snapshot and restore the selected report template."""
    session = sessionmaker(bind=db_engine)()
    row = session.get(AppSetting, "report.template")
    previous = row.value if row else None
    session.close()
    yield
    session = sessionmaker(bind=db_engine)()
    row = session.get(AppSetting, "report.template")
    if previous is None:
        if row is not None:
            session.delete(row)
    elif row is not None:
        row.value = previous
    else:
        session.add(AppSetting(key="report.template", value=previous))
    session.commit()
    session.close()


async def test_report_template_round_trip(
    client, db_engine, clean_report_template, clean_email_settings, clean_report_schedule, clean_scraper_settings,
) -> None:
    """The selected report template is stored and rendered as checked."""
    payload = {
        "email_host": "smtp.gmail.com",
        "email_port": "587",
        "email_username": "sender@example.com",
        "email_password": "",
        "email_sender": "sender@example.com",
        "report_recipient": "receiver@example.com",
        "fetch_interval_minutes": "60",
        "user_agent": "AgentNews/1.0",
        "report_template": "newspaper",
    }

    response = await client.post(
        "/settings/form", data=payload, headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    assert session.get(AppSetting, "report.template").value == "newspaper"
    session.close()

    page = await client.get("/settings")
    assert 'name="report_template" value="newspaper" checked' in page.text
    assert '<details id="report-template-panel"' in page.text
    assert '<details id="report-template-panel" open' not in page.text


async def test_report_template_preview(client) -> None:
    """The preview route renders the selected layout and rejects unknown slugs."""
    response = await client.get("/settings/report-template/newspaper")

    assert response.status_code == 200
    assert 'class="tpl-newspaper"' in response.text

    missing = await client.get("/settings/report-template/does-not-exist")
    assert missing.status_code == 404


def _report_form(times: list[str], *, enabled: bool = True) -> list[tuple[str, str]]:
    pairs = [
        ("email_host", "smtp.gmail.com"),
        ("email_port", "587"),
        ("email_username", "sender@example.com"),
        ("email_password", ""),
        ("email_sender", "sender@example.com"),
        ("report_recipient", "receiver@example.com"),
        ("report_period", "24h"),
        ("fetch_interval_minutes", "60"),
        ("user_agent", "AgentNews/1.0"),
    ]
    pairs.extend(("report_times", value) for value in times)
    pairs.append(("report_enabled", "true" if enabled else "false"))
    return pairs


async def _post_report_form(client, pairs):
    headers = await _csrf_header(client)
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    return await client.post("/settings/form", content=urlencode(pairs), headers=headers)


async def test_report_times_round_trip(
    client, db_engine, clean_email_settings, clean_report_schedule, clean_scraper_settings,
) -> None:
    """Two daily times are stored and rendered as editable rows."""
    response = await _post_report_form(client, _report_form(["06:00", "20:00"]))

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    rows = session.execute(select(ReportSchedule)).scalars().all()
    times = sorted(format_report_time(row.next_send_at, "Europe/Warsaw") for row in rows)
    assert times == ["06:00", "20:00"]
    assert all(row.interval_minutes == 1440 and row.enabled for row in rows)
    session.close()

    page = await client.get("/settings")
    assert page.text.count('name="report_times"') == 2
    assert 'name="report_times" value="06:00"' in page.text
    assert 'name="report_times" value="20:00"' in page.text


async def test_report_times_remove_slot(
    client, db_engine, clean_email_settings, clean_report_schedule, clean_scraper_settings,
) -> None:
    """Saving fewer times deletes the dropped slot."""
    await _post_report_form(client, _report_form(["06:00", "20:00"]))
    response = await _post_report_form(client, _report_form(["06:00"], enabled=False))

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    rows = session.execute(select(ReportSchedule)).scalars().all()
    assert len(rows) == 1
    assert format_report_time(rows[0].next_send_at, "Europe/Warsaw") == "06:00"
    assert rows[0].enabled is False
    session.close()


@pytest.mark.parametrize("times", [["25:00"], ["06:00", "06:00"]])
async def test_report_times_validation(
    client, clean_report_schedule, times,
) -> None:
    """Malformed or duplicate times are rejected."""
    response = await _post_report_form(client, _report_form(times))

    assert response.status_code == 422


async def test_partial_settings_save_preserves_smtp_values(
    client, db_engine, clean_email_settings, clean_scraper_settings,
) -> None:
    """A form that omits SMTP fields must not blank the stored values."""
    stored = {
        "email.host": "smtp.example.com",
        "email.port": "2525",
        "email.username": "keep@example.com",
        "email.sender": "keep@example.com",
        "email.use_tls": "true",
    }
    session = sessionmaker(bind=db_engine)()
    for key, value in stored.items():
        row = session.get(AppSetting, key)
        if row is None:
            session.add(AppSetting(key=key, value=value))
        else:
            row.value = value
    session.commit()
    session.close()

    response = await client.post(
        "/settings/form",
        data={"fetch_interval_minutes": "60", "user_agent": "AgentNews/1.0", "report_recipient": ""},
        headers=await _csrf_header(client),
    )

    assert response.status_code == 200
    session = sessionmaker(bind=db_engine)()
    after = {
        key: session.get(AppSetting, key).value for key in stored
    }
    session.close()
    assert after == stored
