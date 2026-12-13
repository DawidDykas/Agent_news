"""PDF rendering for the e-mail report attachment."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from reportlab.pdfgen.canvas import Canvas

    from app.db.models import CategorySummary

_FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
_REGISTERED: set[str] = set()

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Agent News report",
        "period": "Period",
        "generated": "Generated",
        "overview": "Overview",
        "key_points": "Key points",
        "empty": "No summaries for the selected period.",
        "page": "Page {page}",
    },
    "pl": {
        "title": "Raport Agent News",
        "period": "Okres",
        "generated": "Wygenerowano",
        "overview": "Podsumowanie ogólne",
        "key_points": "Najważniejsze punkty",
        "empty": "Brak podsumowań dla wybranego okresu.",
        "page": "Strona {page}",
    },
    "zh": {
        "title": "Agent News 报告",
        "period": "周期",
        "generated": "生成时间",
        "overview": "总览",
        "key_points": "要点",
        "empty": "所选时间段没有摘要。",
        "page": "第 {page} 页",
    },
}


def _labels(language: str) -> dict[str, str]:
    """Return the label set for a report language.

    :param language: UI/summary language code.
    :returns: Mapping of label names to localized text.
    :rtype: dict[str, str]
    """
    return _LABELS.get(language, _LABELS["en"])


def _register_fonts(language: str) -> tuple[str, str]:
    """Register the fonts used by the document.

    Chinese reports use ReportLab's built-in CID font; Latin scripts use the
    bundled Carlito files so Polish diacritics render correctly.

    :param language: UI/summary language code.
    :returns: Body and bold font names.
    :rtype: tuple[str, str]
    """
    if language == "zh":
        if "STSong-Light" not in _REGISTERED:
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
            _REGISTERED.add("STSong-Light")
        return "STSong-Light", "STSong-Light"

    if "Carlito" not in _REGISTERED:
        pdfmetrics.registerFont(TTFont("Carlito", str(_FONT_DIR / "Carlito-Regular.ttf")))
        pdfmetrics.registerFont(TTFont("Carlito-Bold", str(_FONT_DIR / "Carlito-Bold.ttf")))
        pdfmetrics.registerFontFamily(
            "Carlito",
            normal="Carlito",
            bold="Carlito-Bold",
            italic="Carlito",
            boldItalic="Carlito-Bold",
        )
        _REGISTERED.add("Carlito")
    return "Carlito", "Carlito-Bold"


def _styles(body_font: str, bold_font: str, language: str) -> dict[str, ParagraphStyle]:
    """Build the paragraph styles used by the report layout.

    :param body_font: Registered regular font name.
    :param bold_font: Registered bold font name.
    :param language: UI/summary language code.
    :returns: Styles keyed by role.
    :rtype: dict[str, ParagraphStyle]
    """
    styles = {
        "title": ParagraphStyle(
            "ReportTitle",
            fontName=bold_font,
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#111827"),
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "ReportMeta",
            fontName=body_font,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#6b7280"),
            spaceAfter=6,
        ),
        "section": ParagraphStyle(
            "ReportSection",
            fontName=bold_font,
            fontSize=13.5,
            leading=17,
            textColor=colors.HexColor("#1d4ed8"),
            spaceBefore=12,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            fontName=body_font,
            fontSize=10.5,
            leading=15.5,
            textColor=colors.HexColor("#1f2937"),
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "label": ParagraphStyle(
            "ReportLabel",
            fontName=bold_font,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#374151"),
            spaceBefore=4,
            spaceAfter=2,
        ),
        "bullet": ParagraphStyle(
            "ReportBullet",
            fontName=body_font,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#374151"),
            leftIndent=10,
            bulletIndent=0,
            spaceAfter=2,
        ),
        "empty": ParagraphStyle(
            "ReportEmpty",
            fontName=body_font,
            fontSize=10.5,
            leading=15,
            textColor=colors.HexColor("#6b7280"),
        ),
    }
    if language == "zh":
        for style in styles.values():
            style.wordWrap = "CJK"
    return styles


def _footer(labels: dict[str, str], body_font: str) -> Callable[[Canvas, object], None]:
    """Create the page-number footer callback.

    :param labels: Localized label set.
    :param body_font: Registered regular font name.
    :returns: Callback drawing the footer on a canvas.
    :rtype: Callable
    """

    def draw(canvas: Canvas, doc: object) -> None:
        canvas.saveState()
        canvas.setFont(body_font, 8)
        canvas.setFillColor(colors.HexColor("#9ca3af"))
        canvas.drawCentredString(
            A4[0] / 2,
            10 * mm,
            f"Agent News · {labels['page'].format(page=doc.page)}",
        )
        canvas.restoreState()

    return draw


def build_report_pdf(
    summaries: Iterable[CategorySummary],
    period: str,
    language: str = "en",
    generated_at: datetime | None = None,
) -> bytes:
    """Render category summaries as a styled A4 PDF document.

    :param summaries: Rows belonging to one report period; a ``None`` category
        is treated as the aggregate overview.
    :param period: Summary window such as ``24h`` or ``7d``.
    :param language: Language used for headings and labels.
    :param generated_at: Timestamp shown in the header, defaults to now (UTC).
    :returns: Complete PDF document bytes.
    :rtype: bytes
    :raises OSError: If a bundled font file cannot be read.
    """
    labels = _labels(language)
    body_font, bold_font = _register_fonts(language)
    styles = _styles(body_font, bold_font, language)
    generated = generated_at or datetime.now(UTC)
    rows = list(summaries)
    overview = [row for row in rows if row.category is None]
    categories = sorted(
        (row for row in rows if row.category is not None),
        key=lambda row: row.category.name.casefold(),
    )

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=labels["title"],
        author="Agent News",
        subject=f"{labels['title']} · {period}",
    )

    story: list = [
        Paragraph(escape(labels["title"]), styles["title"]),
        Paragraph(
            escape(
                f"{labels['period']}: {period} · "
                f"{labels['generated']}: {generated.strftime('%Y-%m-%d %H:%M UTC')}",
            ),
            styles["meta"],
        ),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e5e7eb")),
    ]

    if not rows:
        story.append(Spacer(1, 8))
        story.append(Paragraph(escape(labels["empty"]), styles["empty"]))

    for row in overview + categories:
        heading = labels["overview"] if row.category is None else row.category.name
        text = (row.summary_text or "").strip()
        story.append(Paragraph(escape(heading), styles["section"]))
        if text:
            story.append(Paragraph(escape(text).replace("\n", "<br/>"), styles["body"]))
        points = [str(point) for point in (row.key_points or []) if str(point).strip()]
        if points:
            story.append(Paragraph(escape(labels["key_points"]), styles["label"]))
            for point in points:
                story.append(Paragraph(f"• {escape(point)}", styles["bullet"]))
        story.append(Spacer(1, 6))

    footer = _footer(labels, body_font)
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
