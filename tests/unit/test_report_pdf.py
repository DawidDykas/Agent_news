"""PDF report rendering and e-mail attachments."""

from types import SimpleNamespace

from app.services.report_pdf import _ordered_rows, build_report_pdf
from app.workers.tasks.ai import _build_report_message


def _summary(category: str | None, text: str, points: list[str]) -> SimpleNamespace:
    return SimpleNamespace(
        category=None if category is None else SimpleNamespace(name=category),
        summary_text=text,
        key_points=points,
    )


def test_build_report_pdf_renders_summaries_and_embedded_font() -> None:
    rows = [
        _summary(None, "Przegląd dnia.", ["Punkt ogólny"]),
        _summary("Technologia", "ąęćłńóśźż\nDruga linia.", ["AI"]),
    ]

    data = build_report_pdf(rows, period="24h", language="pl")

    assert data.startswith(b"%PDF-")
    assert len(data) > 3000
    assert b"Carlito" in data


def test_build_report_pdf_handles_empty_period() -> None:
    data = build_report_pdf([], period="7d", language="en")

    assert data.startswith(b"%PDF-")
    assert len(data) > 1000


def test_build_report_pdf_supports_chinese_labels() -> None:
    data = build_report_pdf(
        [_summary("科技", "今日摘要。", ["要点一"])], period="24h", language="zh",
    )

    assert data.startswith(b"%PDF-")


def test_personalized_pdf_uses_preference_weights() -> None:
    rows = [
        _summary(None, "Overview.", []),
        _summary("Sport", "Sport news.", []),
        _summary("Technology", "Tech news.", []),
        _summary("World", "World news.", []),
    ]

    data = build_report_pdf(
        rows,
        period="24h",
        language="pl",
        preferences={"Technology": 7},
        personalized=True,
    )

    assert data.startswith(b"%PDF-")
    assert b"Carlito" in data


def test_general_order_is_alphabetical() -> None:
    rows = [
        _summary("World", "", []),
        _summary(None, "", []),
        _summary("Technology", "", []),
        _summary("Sport", "", []),
    ]

    ordered = _ordered_rows(rows, personalized=False, preferences={"Technology": 7})

    assert [row.category.name if row.category else None for row in ordered] == [
        None, "Sport", "Technology", "World",
    ]


def test_personalized_order_keeps_only_preferred_categories() -> None:
    rows = [
        _summary("World", "", []),
        _summary(None, "", []),
        _summary("Technology", "", []),
        _summary("Sport", "", []),
    ]

    ordered = _ordered_rows(rows, personalized=True, preferences={"Technology": 7})

    assert [row.category.name if row.category else None for row in ordered] == [
        None, "Technology",
    ]


def test_personalized_without_preferences_falls_back_to_all_categories() -> None:
    rows = [
        _summary(None, "", []),
        _summary("World", "", []),
        _summary("Technology", "", []),
    ]

    ordered = _ordered_rows(rows, personalized=True, preferences={})

    assert [row.category.name if row.category else None for row in ordered] == [
        None, "Technology", "World",
    ]


def test_report_message_attaches_general_and_personalized_pdfs() -> None:
    rows = [_summary("Technologia", "Streszczenie.", ["AI", "Chmura"])]

    message = _build_report_message(
        rows,
        "24h",
        "odbiorca@example.com",
        "nadawca@example.com",
        "pl",
        {"Technologia": 7},
    )

    attachments = {part.get_filename(): part for part in message.iter_attachments()}
    assert set(attachments) == {
        "agent-news-report-24h.pdf",
        "agent-news-personalized-24h.pdf",
    }
    payloads = {}
    for name, attachment in attachments.items():
        assert attachment.get_content_type() == "application/pdf"
        payload = attachment.get_payload(decode=True)
        assert payload is not None and payload.startswith(b"%PDF-")
        payloads[name] = payload
    assert payloads["agent-news-report-24h.pdf"] != payloads["agent-news-personalized-24h.pdf"]
