"""HTML-to-PDF rendering for report e-mail attachments."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from app.services.report_templates import (
    DEFAULT_TEMPLATE,
    build_report_context,
    render_report_html,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from app.db.models import CategorySummary

_FONT_DIR = Path(__file__).resolve().parents[1] / "static" / "fonts"


def build_report_pdf(  # noqa: PLR0913
    summaries: Iterable[CategorySummary],
    period: str,
    language: str = "en",
    generated_at: datetime | None = None,
    preferences: Mapping[str, int] | None = None,
    personalized: bool = False,
    template: str = DEFAULT_TEMPLATE,
) -> bytes:
    """Render summaries as a styled A4 PDF using the selected template.

    :param summaries: Rows belonging to one report period; a ``None`` category
        is treated as the aggregate overview.
    :param period: Summary window such as ``24h`` or ``7d``.
    :param language: Language used for headings and labels.
    :param generated_at: Timestamp shown in the header, defaults to now (UTC).
    :param preferences: Category name to weight mapping used by the
        personalized variant.
    :param personalized: Keep only preferred categories and show weight badges.
    :param template: Template slug; unknown slugs fall back to the default.
    :returns: Complete PDF document bytes.
    :rtype: bytes
    :raises OSError: If WeasyPrint or its system libraries are unavailable.
    """
    context = build_report_context(
        summaries,
        period,
        language=language,
        preferences=preferences,
        personalized=personalized,
        generated_at=generated_at or datetime.now(UTC),
    )
    html_document = render_report_html(
        context,
        template,
        font_prefix="",
        print_mode=True,
    )
    from weasyprint import HTML  # noqa: PLC0415

    return HTML(string=html_document, base_url=str(_FONT_DIR)).write_pdf()
