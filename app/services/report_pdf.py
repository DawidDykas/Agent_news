"""PDF rendering for the report e-mail attachments.

Two documents are produced from the same summary rows: the general report keeps
every category in alphabetical order, while the personalized report keeps only
categories with a preference weight and sorts them by it.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from reportlab.pdfgen.canvas import Canvas

    from app.db.models import CategorySummary

_FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
_REGISTERED: set[str] = set()
_CONTENT_WIDTH = A4[0] - 40 * mm

_HERO_BG = colors.HexColor("#1d4ed8")
_HERO_META = colors.HexColor("#dbeafe")
_CARD_BG = colors.HexColor("#f8fafc")
_CARD_BORDER = colors.HexColor("#e2e8f0")
_TEXT = colors.HexColor("#1f2937")
_MUTED = colors.HexColor("#64748b")
_OVERVIEW_ACCENT = colors.HexColor("#7c3aed")
_CATEGORY_ACCENT = colors.HexColor("#2563eb")

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "general_title": "Agent News report",
        "personalized_title": "Personalized report",
        "period": "Period",
        "generated": "Generated",
        "overview": "Overview",
        "key_points": "Key points",
        "empty": "No summaries for the selected period.",
        "page": "Page {page}",
        "preferences": "Preferences",
        "no_preferences": "No category preferences configured.",
        "preference_badge": "Preference: {weight}/10",
    },
    "pl": {
        "general_title": "Raport Agent News",
        "personalized_title": "Raport spersonalizowany",
        "period": "Okres",
        "generated": "Wygenerowano",
        "overview": "Podsumowanie ogólne",
        "key_points": "Najważniejsze punkty",
        "empty": "Brak podsumowań dla wybranego okresu.",
        "page": "Strona {page}",
        "preferences": "Preferencje",
        "no_preferences": "Brak zdefiniowanych preferencji kategorii.",
        "preference_badge": "Preferencja: {weight}/10",
    },
    "zh": {
        "general_title": "Agent News 报告",
        "personalized_title": "个性化报告",
        "period": "周期",
        "generated": "生成时间",
        "overview": "总览",
        "key_points": "要点",
        "empty": "所选时间段没有摘要。",
        "page": "第 {page} 页",
        "preferences": "偏好",
        "no_preferences": "未设置分类偏好。",
        "preference_badge": "偏好: {weight}/10",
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
        "hero_title": ParagraphStyle(
            "ReportHeroTitle",
            fontName=bold_font,
            fontSize=20,
            leading=24,
            textColor=colors.white,
            spaceAfter=3,
        ),
        "hero_meta": ParagraphStyle(
            "ReportHeroMeta",
            fontName=body_font,
            fontSize=9,
            leading=12.5,
            textColor=_HERO_META,
        ),
        "section": ParagraphStyle(
            "ReportSection",
            fontName=bold_font,
            fontSize=13,
            leading=16,
            textColor=_CATEGORY_ACCENT,
            spaceAfter=3,
        ),
        "badge": ParagraphStyle(
            "ReportBadge",
            fontName=body_font,
            fontSize=8.5,
            leading=11,
            textColor=_CATEGORY_ACCENT,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            fontName=body_font,
            fontSize=10.5,
            leading=15.5,
            textColor=_TEXT,
            alignment=TA_JUSTIFY,
            spaceAfter=2,
        ),
        "label": ParagraphStyle(
            "ReportLabel",
            fontName=bold_font,
            fontSize=9,
            leading=12,
            textColor=_MUTED,
            spaceBefore=5,
            spaceAfter=2,
        ),
        "bullet": ParagraphStyle(
            "ReportBullet",
            fontName=body_font,
            fontSize=9.5,
            leading=13.5,
            textColor=_TEXT,
            alignment=TA_LEFT,
            leftIndent=12,
            spaceAfter=1.5,
        ),
        "empty": ParagraphStyle(
            "ReportEmpty",
            fontName=body_font,
            fontSize=10.5,
            leading=15,
            textColor=_MUTED,
        ),
    }
    if language == "zh":
        for style in styles.values():
            style.wordWrap = "CJK"
    return styles


def _ordered_rows(
    rows: Iterable[CategorySummary],
    personalized: bool,
    preferences: Mapping[str, int] | None,
) -> list[CategorySummary]:
    """Order summary rows for one report variant.

    The overview row always comes first. The general report lists every category
    alphabetically; the personalized report keeps only categories with a
    positive preference weight, sorted by that weight.

    :param rows: Summary rows for the period.
    :param personalized: Limit and sort categories by preference weight.
    :param preferences: Category name to weight mapping.
    :returns: Ordered rows.
    :rtype: list[CategorySummary]
    """
    items = list(rows)
    overview = [row for row in items if row.category is None]
    categories = [row for row in items if row.category is not None]
    weights = preferences or {}
    active = {name: weight for name, weight in weights.items() if weight > 0}
    if personalized:
        if active:
            categories = [row for row in categories if row.category.name in active]
        categories.sort(
            key=lambda row: (-weights.get(row.category.name, 0), row.category.name.casefold()),
        )
    else:
        categories.sort(key=lambda row: row.category.name.casefold())
    return overview + categories


def _preference_line(preferences: Mapping[str, int] | None, labels: dict[str, str]) -> str:
    """Render the preference summary shown in the personalized header.

    :param preferences: Category name to weight mapping.
    :param labels: Localized label set.
    :returns: Header line, or a placeholder when no preferences exist.
    :rtype: str
    """
    active = sorted(
        ((name, weight) for name, weight in (preferences or {}).items() if weight > 0),
        key=lambda item: (-item[1], item[0].casefold()),
    )
    if not active:
        return f"{labels['preferences']}: {labels['no_preferences']}"
    listed = ", ".join(f"{name} {weight}/10" for name, weight in active[:6])
    return f"{labels['preferences']}: {listed}"


def _card(flowables: list, accent: colors.Color) -> Table:
    """Wrap flowables in a rounded, tinted section card.

    :param flowables: Card content.
    :param accent: Colour of the left accent bar.
    :returns: Styled single-cell table.
    :rtype: Table
    """
    card = Table([[flowables]], colWidths=[_CONTENT_WIDTH])
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), _CARD_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, _CARD_BORDER),
        ("LINEBEFORE", (0, 0), (0, -1), 3, accent),
        ("ROUNDEDCORNERS", [7, 7, 7, 7]),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    return card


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
        canvas.setFillColor(colors.HexColor("#94a3b8"))
        canvas.drawCentredString(
            A4[0] / 2,
            10 * mm,
            f"Agent News · {labels['page'].format(page=doc.page)}",
        )
        canvas.restoreState()

    return draw


def build_report_pdf(  # noqa: PLR0913
    summaries: Iterable[CategorySummary],
    period: str,
    language: str = "en",
    generated_at: datetime | None = None,
    preferences: Mapping[str, int] | None = None,
    personalized: bool = False,
) -> bytes:
    """Render category summaries as a styled A4 PDF document.

    :param summaries: Rows belonging to one report period; a ``None`` category
        is treated as the aggregate overview.
    :param period: Summary window such as ``24h`` or ``7d``.
    :param language: Language used for headings and labels.
    :param generated_at: Timestamp shown in the header, defaults to now (UTC).
    :param preferences: Category name to weight mapping used by the
        personalized variant.
    :param personalized: Keep only preferred categories, sorted by weight, and
        show the weight badge.
    :returns: Complete PDF document bytes.
    :rtype: bytes
    :raises OSError: If a bundled font file cannot be read.
    """
    labels = _labels(language)
    body_font, bold_font = _register_fonts(language)
    styles = _styles(body_font, bold_font, language)
    generated = generated_at or datetime.now(UTC)
    title = labels["personalized_title"] if personalized else labels["general_title"]

    header_content = [
        Paragraph(escape(title), styles["hero_title"]),
        Paragraph(
            escape(
                f"{labels['period']}: {period} · "
                f"{labels['generated']}: {generated.strftime('%Y-%m-%d %H:%M UTC')}",
            ),
            styles["hero_meta"],
        ),
    ]
    if personalized:
        header_content.append(
            Paragraph(escape(_preference_line(preferences, labels)), styles["hero_meta"]),
        )
    header = Table([[header_content]], colWidths=[_CONTENT_WIDTH])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), _HERO_BG),
        ("ROUNDEDCORNERS", [9, 9, 9, 9]),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))

    story: list = [header, Spacer(1, 12)]
    rows = _ordered_rows(summaries, personalized, preferences)
    weights = preferences or {}
    section_styles = {
        True: ParagraphStyle(
            "ReportSectionOverview", parent=styles["section"], textColor=_OVERVIEW_ACCENT,
        ),
        False: ParagraphStyle(
            "ReportSectionCategory", parent=styles["section"], textColor=_CATEGORY_ACCENT,
        ),
    }

    if not rows:
        story.append(_card([Paragraph(escape(labels["empty"]), styles["empty"])], _MUTED))
        story.append(Spacer(1, 8))

    for row in rows:
        is_overview = row.category is None
        heading = labels["overview"] if is_overview else row.category.name
        accent = _OVERVIEW_ACCENT if is_overview else _CATEGORY_ACCENT
        content: list = [Paragraph(escape(heading), section_styles[is_overview])]
        weight = weights.get(heading, 0) if personalized and not is_overview else 0
        if weight > 0:
            content.append(
                Paragraph(
                    escape(labels["preference_badge"].format(weight=weight)),
                    styles["badge"],
                ),
            )
        text = (row.summary_text or "").strip()
        if text:
            content.append(Paragraph(escape(text).replace("\n", "<br/>"), styles["body"]))
        points = [str(point) for point in (row.key_points or []) if str(point).strip()]
        if points:
            content.append(Paragraph(escape(labels["key_points"]), styles["label"]))
            for point in points:
                content.append(Paragraph(f"• {escape(point)}", styles["bullet"]))
        story.append(_card(content, accent))
        story.append(Spacer(1, 8))

    story.append(HRFlowable(width="100%", thickness=0.5, color=_CARD_BORDER))
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=title,
        author="Agent News",
        subject=f"{title} · {period}",
    )
    footer = _footer(labels, body_font)
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
