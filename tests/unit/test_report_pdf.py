"""PDF report rendering and e-mail attachment."""

from types import SimpleNamespace

from app.services.report_pdf import build_report_pdf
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


def test_report_message_attaches_pdf() -> None:
    rows = [_summary("Technologia", "Streszczenie.", ["AI", "Chmura"])]

    message = _build_report_message(
        rows, "24h", "odbiorca@example.com", "nadawca@example.com", "pl",
    )

    attachments = list(message.iter_attachments())
    assert len(attachments) == 1
    attachment = attachments[0]
    assert attachment.get_content_type() == "application/pdf"
    assert attachment.get_filename() == "agent-news-report-24h.pdf"
    payload = attachment.get_payload(decode=True)
    assert payload is not None and payload.startswith(b"%PDF-")
    assert message.get_body(preferencelist=("plain",)).get_content().startswith("Technologia")
