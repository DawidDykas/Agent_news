"""PDF report rendering and e-mail attachments."""

from types import SimpleNamespace

import pytest

from app.services.report_pdf import build_report_pdf
from app.services.report_templates import (
    _ordered_rows,
    build_report_context,
    render_report_html,
)
from app.workers.tasks.ai import _build_report_message

pytest.importorskip("weasyprint")


def _summary(
    category: str | None,
    text: str,
    points: list[str],
    article_ids: list[str] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        category=None if category is None else SimpleNamespace(name=category),
        summary_text=text,
        key_points=points,
        article_ids=article_ids or [],
    )


def test_build_report_pdf_renders_summaries() -> None:
    rows = [
        _summary(None, "Przegląd dnia.", ["Punkt ogólny"]),
        _summary("Technologia", "ąęćłńóśźż\nDruga linia.", ["AI"]),
    ]

    data = build_report_pdf(rows, period="24h", language="pl")

    assert data.startswith(b"%PDF-")
    assert len(data) > 3000


def test_build_report_pdf_handles_empty_period() -> None:
    data = build_report_pdf([], period="7d", language="en")

    assert data.startswith(b"%PDF-")
    assert len(data) > 1000


def test_build_report_pdf_supports_chinese_labels() -> None:
    data = build_report_pdf(
        [_summary("科技", "今日摘要。", ["要点一"])], period="24h", language="zh",
    )

    assert data.startswith(b"%PDF-")


def test_build_report_pdf_uses_selected_template() -> None:
    rows = [_summary("Technology", "Tech news.", ["AI"])]

    classic = build_report_pdf(rows, period="24h", language="en", template="classic")
    newspaper = build_report_pdf(rows, period="24h", language="en", template="newspaper")

    assert classic.startswith(b"%PDF-")
    assert newspaper.startswith(b"%PDF-")
    assert classic != newspaper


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


def test_report_html_marks_template_and_content() -> None:
    context = build_report_context(
        [_summary("Technologia", "Streszczenie.", ["AI"])], "24h", "pl",
    )

    document = render_report_html(context, "newspaper", font_prefix="/static/fonts/")

    assert 'class="tpl-newspaper"' in document
    assert "Technologia" in document
    assert "/static/fonts/Carlito-Regular.ttf" in document


def test_gradient_report_lists_contents_with_story_counts() -> None:
    context = build_report_context(
        [
            _summary("Technology", "Tech.", [], ["1", "2"]),
            _summary("World", "World.", [], ["3"]),
        ],
        "24h",
        "en",
    )

    document = render_report_html(context, "gradient")

    assert 'class="toc"' in document
    assert "In this report" in document
    assert "2 stories" in document
    assert 'class="toc"' not in render_report_html(context, "classic")


def test_report_message_attaches_general_and_personalized_pdfs() -> None:
    rows = [_summary("Technologia", "Streszczenie.", ["AI", "Chmura"])]

    message = _build_report_message(
        rows,
        "24h",
        "odbiorca@example.com",
        "nadawca@example.com",
        "pl",
        {"Technologia": 7},
        "classic",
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


def test_story_count_uses_unique_article_ids() -> None:
    rows = [
        _summary(None, "", [], ["1", "2"]),
        _summary("Technology", "", [], ["2", "3"]),
        _summary("World", "", [], ["3", "4"]),
    ]

    context = build_report_context(rows, "24h", "en")

    assert "4 stories" in context["meta"]


def test_personalized_story_count_ignores_the_global_overview() -> None:
    rows = [
        _summary(None, "", [], ["1", "2", "3"]),
        _summary("Technology", "", [], ["2"]),
    ]

    context = build_report_context(
        rows, "24h", "en", preferences={"Technology": 7}, personalized=True,
    )

    assert "1 stories" in context["meta"]
