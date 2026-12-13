"""Report layout templates shared by the settings preview and the PDF export.

The same markup and CSS drive both the live preview shown on the settings page
and the PDF generated for e-mail reports. A small set of print overrides keeps
layouts that rely on CSS grid, floats or vertical text paginating cleanly in
WeasyPrint.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.db.models import Category, UserPreference

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from sqlalchemy.orm import Session

    from app.db.models import CategorySummary

DEFAULT_TEMPLATE = "classic"

_SHARED_CSS = "\n*{box-sizing:border-box}\nhtml,body{margin:0;background:#dbe0e6;font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}\n.page{width:794px;min-height:1123px;margin:0 auto;background:#fff;padding:56px 60px;display:flex;flex-direction:column;position:relative;overflow:hidden;color:#111827}\n.brand{font-size:10px;letter-spacing:.2em;text-transform:uppercase;font-weight:800}\n.kicker{font-size:10px;letter-spacing:.14em;text-transform:uppercase;font-weight:700;opacity:.85}\n.hero-top{display:flex;justify-content:space-between;align-items:center;gap:16px}\n.hero h1{font-size:42px;line-height:1.02;margin:16px 0 8px;letter-spacing:-.02em}\n.meta{font-size:10.5px;letter-spacing:.05em;opacity:.8}\nmain{margin-top:26px}\nh2{font-size:17px;line-height:1.2;margin:0}\np{font-size:10.9px;line-height:1.64;text-align:justify;margin:6px 0 0;hyphens:auto}\n.points{margin:9px 0 0;padding-left:16px;font-size:10px;line-height:1.55}\n.points li{margin:2px 0}\n.cat-head{display:flex;align-items:baseline;gap:10px}\n.num{display:none;font-weight:800}\n.rail{display:none}\nfooter{margin-top:auto;padding-top:16px;display:flex;justify-content:space-between;font-size:9px;letter-spacing:.06em;color:#9ca3af;border-top:1px solid #e5e7eb;text-transform:uppercase}\n"

_VARIANTS: tuple[tuple[str, str, str, str], ...] = (('classic', '01 · Classic Blue', 'Niebieski pasek nagłówka, karty z lewym akcentem, spokojna typografia.', '\n.hero{background:#1d4ed8;color:#fff;border-radius:16px;padding:30px 32px}\n.hero h1{font-size:38px}\nmain{margin-top:24px}\n.overview,.cat{background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid #2563eb;border-radius:10px;padding:16px 18px;margin-bottom:14px}\n.overview{border-left-color:#7c3aed}\n'), ('editorial', '02 · Editorial Serif', 'Gazetowy krój szeryfowy, podwójna linia, inicjał w leadzie, dużo powietrza.', "\n.page{font-family:Georgia,'Times New Roman',serif;padding:64px 72px}\n.hero{border-bottom:3px double #111827;padding-bottom:16px}\n.hero h1{font-size:52px;font-weight:400;letter-spacing:-.03em;margin:18px 0 10px}\n.brand{font-family:inherit;letter-spacing:.24em}\n.kicker{font-family:inherit}\n.overview p:first-of-type::first-letter{float:left;font-size:46px;line-height:.86;padding:6px 8px 0 0;font-weight:700}\n.cat{margin-top:26px;padding-top:18px;border-top:1px solid #d1d5db}\n.cat h2{font-size:21px;font-weight:400;font-style:italic}\np{font-size:11.2px}\n"), ('dark', '03 · Dark Magazine', 'Ciemny hero, dwukolumnowa treść, szeryfowe body i czerwony akcent.', '\n.page{background:#0f1115;color:#e5e7eb;padding:0 0 40px}\n.hero{background:#161922;padding:48px 60px 34px;border-bottom:1px solid #262b36}\n.hero h1{font-size:54px;color:#fff;font-weight:800}\n.hero .kicker{color:#f87171}\nmain{padding:0 60px}\n.overview{background:#1a1e28;border:1px solid #262b36;border-radius:12px;padding:20px;margin-top:26px}\n.cats{column-count:2;column-gap:28px;margin-top:8px}\n.cat{break-inside:avoid;margin-top:20px}\n.cat h2{color:#fca5a5;font-family:Georgia,serif;font-size:19px;font-weight:400}\n.page p{color:#cbd5e1;font-family:Georgia,serif;font-size:10.6px}\n.points{color:#94a3b8}\nfooter{color:#64748b;border-top-color:#262b36;padding:16px 60px 0}\n'), ('diagonal', '04 · Split Diagonal', 'Ukośny blok koloru w hero i wielkie numery sekcji w tle.', '\n.hero{position:relative;padding:34px 32px;color:#fff;background:#0f172a;border-radius:14px;overflow:hidden}\n.hero::after{content:"";position:absolute;inset:0 0 0 56%;background:linear-gradient(135deg,#06b6d4,#3b82f6);clip-path:polygon(28% 0,100% 0,100% 100%,0 100%)}\n.hero-top,.hero h1,.hero .meta{position:relative;z-index:1}\n.hero h1{font-size:40px;max-width:60%}\n.cat{position:relative;padding:14px 0 6px 64px;border-bottom:1px solid #e5e7eb}\n.num{display:block;position:absolute;left:0;top:8px;font-size:38px;color:#e2e8f0;line-height:1;font-weight:900}\n.cat h2{color:#0e7490}\n'), ('swiss', '05 · Swiss Minimal', 'Biel, czerń, wielka typografia, cienkie linie siatki i jeden czerwony akcent.', "\n.page{padding:64px 64px;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif}\n.hero{border-bottom:2px solid #111;padding-bottom:20px}\n.hero h1{font-size:64px;font-weight:800;letter-spacing:-.045em;line-height:.94;margin:22px 0 12px}\n.kicker{color:#dc2626}\n.overview{margin-top:26px;padding-bottom:18px;border-bottom:1px solid #111}\n.cats{display:grid;grid-template-columns:1fr 1fr;gap:0 34px}\n.cat{padding:18px 0;border-bottom:1px solid #d4d4d4}\n.cat h2{font-size:12px;letter-spacing:.16em;text-transform:uppercase}\n.cat p{font-size:10.2px}\n.overview h2{font-size:12px;letter-spacing:.16em;text-transform:uppercase}\n"), ('emerald', '06 · Emerald Cards', 'Szmaragdowy hero-pill, miękkie karty z cieniem i chipy kategorii.', '\n.page{background:#f6fdf9}\n.hero{background:#059669;color:#fff;border-radius:999px;padding:26px 40px}\n.hero h1{font-size:34px;margin:10px 0 6px}\n.overview,.cat{background:#fff;border-radius:14px;padding:18px 20px;margin-bottom:14px;box-shadow:0 8px 24px rgba(5,150,105,.08);border:1px solid #d1fae5}\n.cat h2{color:#047857;font-size:18px}\n.overview h2{color:#065f46}\n.points li::marker{color:#10b981}\n'), ('sidebar', '07 · Sidebar Brief', 'Stała lewa kolumna z etykietami, treść po prawej jak w raporcie analitycznym.', '\n.page{display:grid;grid-template-columns:168px 1fr;gap:0 32px;padding:0 0 40px}\n.hero{grid-column:1/-1;background:#111827;color:#fff;padding:38px 56px}\n.hero h1{font-size:38px}\n.rail{display:block;grid-column:1;padding:24px 0 0 40px;border-right:1px solid #e5e7eb}\n.rail h3{font-size:9px;letter-spacing:.18em;text-transform:uppercase;color:#9ca3af;margin:0 0 8px}\n.rail ul{list-style:none;padding:0;margin:0;font-size:10px;line-height:1.9;color:#374151}\nmain{grid-column:2;padding:26px 56px 0 0}\n.cat h2{font-size:15px;border-bottom:2px solid #111827;display:inline-block;padding-bottom:2px}\n.cat{margin-top:20px}\nfooter{grid-column:1/-1;margin:24px 56px 0}\n'), ('timeline', '08 · Timeline', 'Pionowa os czasu z kropkami i datami — narracja czytana sekwencyjnie.', '\n.hero{padding-bottom:18px;border-bottom:1px solid #e5e7eb}\n.hero h1{font-size:44px}\n.overview{margin-top:22px;padding:16px 18px;background:#fff7ed;border-radius:12px;border:1px solid #fed7aa}\nmain{position:relative;margin-top:28px;padding-left:26px}\nmain::before{content:"";position:absolute;left:6px;top:6px;bottom:0;width:2px;background:#e5e7eb}\n.cat{position:relative;margin-bottom:22px;padding-left:18px}\n.cat::before{content:"";position:absolute;left:-26px;top:6px;width:12px;height:12px;border-radius:50%;background:#f97316;border:3px solid #fff;box-shadow:0 0 0 2px #fdba74}\n.cat h2{font-size:16px}\n.cat .num{display:inline;font-size:9px;color:#f97316;letter-spacing:.1em}\n'), ('gradient', '09 · Gradient Glass', 'Gradientowy hero i półprzezroczyste karty — nowoczesny, miękki i lekki.', '\n@page{background:linear-gradient(160deg,#eef2ff 0%,#fdf2f8 100%)}\n.page{background:radial-gradient(680px 420px at 108% -8%,rgba(219,39,119,.14),transparent 62%),radial-gradient(560px 380px at -12% 108%,rgba(79,70,229,.16),transparent 62%),linear-gradient(160deg,#eef2ff 0%,#fdf2f8 100%);padding:52px 54px}\n.hero{position:relative;overflow:hidden;background:linear-gradient(120deg,#4338ca 0%,#7e22ce 48%,#db2777 100%);color:#fff;border-radius:22px;padding:34px 36px 32px;box-shadow:0 18px 45px rgba(76,29,149,.28)}\n.hero::after{content:"";position:absolute;right:-70px;top:-90px;width:260px;height:260px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.34),transparent 68%)}\n.hero-top,.hero h1,.hero .meta{position:relative;z-index:1}\n.hero h1{font-size:38px}\nmain{margin-top:22px}\n.overview,.cat{background:rgba(255,255,255,.86);border:1px solid rgba(255,255,255,.95);border-radius:18px;padding:18px 20px;margin-bottom:12px;box-shadow:0 12px 30px rgba(76,29,149,.10)}\n.overview{background:linear-gradient(135deg,rgba(255,255,255,.94),rgba(253,242,248,.9));border-color:rgba(219,39,119,.18)}\n.cat h2::before,.overview h2::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:linear-gradient(135deg,#7c3aed,#db2777);margin-right:9px;vertical-align:middle}\n.cat h2{color:#6d28d9}\n.overview h2{color:#be185d}\np{color:#1f2937}\nfooter{border-top:1px solid rgba(109,40,217,.18);color:#6b7280}\n.toc{background:rgba(255,255,255,.82);border:1px solid rgba(255,255,255,.95);border-radius:18px;padding:16px 20px 14px;margin-bottom:12px;box-shadow:0 12px 30px rgba(76,29,149,.10);break-inside:avoid}\n.toc h2{color:#6d28d9;font-size:15px}\n.toc h2::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:linear-gradient(135deg,#7c3aed,#db2777);margin-right:9px;vertical-align:middle}\n.toc ol{list-style:none;margin:10px 0 0;padding:0;columns:2;column-gap:26px;font-size:10px}\n.toc li{display:flex;justify-content:space-between;gap:10px;padding:3px 0;color:#374151;break-inside:avoid}\n.toc .count{color:#8b5cf6;white-space:nowrap}'), ('newspaper', '10 · Newspaper', 'Masthead jak w gazecie, dwie kolumny, inicjał i klasyczne szeryfy.', "\n.page{font-family:Georgia,'Times New Roman',serif;padding:48px 54px}\n.hero{text-align:center;border-bottom:4px solid #111;padding-bottom:14px}\n.hero-top{justify-content:center;gap:40px;font-size:9px;letter-spacing:.22em;text-transform:uppercase;border-top:1px solid #111;border-bottom:1px solid #111;padding:6px 0}\n.hero h1{font-size:56px;font-weight:700;letter-spacing:-.03em;margin:12px 0 4px}\n.hero .meta{font-size:9px;letter-spacing:.16em;text-transform:uppercase}\nmain{margin-top:18px}\n.overview{column-count:2;column-gap:26px;column-rule:1px solid #d1d5db;padding-bottom:14px;border-bottom:1px solid #d1d5db}\n.overview h2{column-span:all;font-size:20px;margin-bottom:6px}\n.overview p:first-of-type::first-letter{float:left;font-size:40px;line-height:.85;padding:5px 6px 0 0;font-weight:700}\n.cats{column-count:2;column-gap:26px;column-rule:1px solid #e5e7eb;margin-top:14px}\n.cat{break-inside:avoid;margin-bottom:16px}\n.cat h2{font-size:18px;border-bottom:1px solid #111;padding-bottom:2px}\n"), ('amber', '11 · Amber Warm', 'Ciepłe tło, bursztynowe akcenty i duże numery sekcji.', '\n.page{background:#fffbf2}\n.hero{padding:28px 30px;border:1px solid #fde68a;background:#fffbeb;border-radius:14px}\n.hero h1{font-size:42px;color:#92400e}\n.kicker{color:#b45309}\n.overview,.cat{border-bottom:1px solid #fde68a;padding:16px 0 18px}\n.cat-head{align-items:center}\n.num{display:block;font-size:26px;color:#f59e0b;line-height:1;min-width:44px}\n.cat h2{color:#92400e;font-size:18px}\n.points li::marker{color:#f59e0b}\n'), ('violetgrid', '12 · Violet Grid', 'Fioletowy hero, siatka kart 2×N i wyraźne chipy kategorii.', '\n.hero{background:#5b21b6;color:#fff;border-radius:12px;padding:30px 32px}\n.hero h1{font-size:40px}\n.cats{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:16px}\n.overview{background:#f5f3ff;border:1px solid #ddd6fe;border-radius:12px;padding:18px 20px}\n.cat{background:#fff;border:1px solid #ddd6fe;border-radius:12px;padding:16px;break-inside:avoid}\n.cat h2{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#6d28d9;background:#ede9fe;display:inline-block;padding:4px 8px;border-radius:99px}\n.cat p{font-size:10px}\n'), ('mono', '13 · Monochrome', 'Wyłącznie szarości i hairline — maksymalna powaga i minimalizm.', '\n.page{color:#18181b;padding:62px 66px}\n.hero{padding-bottom:22px;border-bottom:1px solid #18181b}\n.hero h1{font-size:46px;font-weight:300}\n.kicker{color:#71717a}\n.overview{margin-top:22px}\n.cat{margin-top:24px;padding-top:14px;border-top:1px solid #e4e4e7}\n.cat h2{font-size:13px;letter-spacing:.12em;text-transform:uppercase;font-weight:600}\np{color:#3f3f46;font-size:10.6px}\n.points{color:#52525b}\nfooter{color:#a1a1aa}\n'), ('tealcompact', '14 · Teal Compact', 'Gęsty, dwukolumnowy układ do szybkiego czytania, morskie akcenty.', '\n.page{padding:44px 48px}\n.hero{border-left:8px solid #0d9488;padding:6px 0 6px 18px}\n.hero h1{font-size:34px;margin:8px 0 4px}\n.overview{background:#f0fdfa;border:1px solid #99f6e4;border-radius:8px;padding:12px 14px;margin-top:16px}\n.overview p{font-size:9.8px;line-height:1.5}\n.cats{column-count:2;column-gap:24px;margin-top:12px}\n.cat{break-inside:avoid;margin-top:14px;padding-top:10px;border-top:2px solid #0d9488}\n.cat h2{font-size:13px;color:#0f766e;text-transform:uppercase;letter-spacing:.08em}\n.cat p,.cat .points{font-size:9.2px;line-height:1.45}\n'), ('blocks', '15 · Bold Blocks', 'Każda sekcja z pełnym blokiem koloru — mocny, plakatowy rytm.', '\n.hero{padding:0}\n.hero h1{font-size:56px;font-weight:900;line-height:.92;margin:14px 0 10px;max-width:88%}\n.kicker{display:inline-block;background:#111827;color:#fff;padding:5px 10px}\n.overview{margin-top:20px}\n.cat{margin-top:14px}\n.cat-head{background:#111827;color:#fff;padding:8px 12px;border-radius:4px}\n.cat:nth-child(even) .cat-head{background:#2563eb}\n.cat h2{font-size:15px;letter-spacing:.04em}\n.cat p{padding:0 2px}\n.page p{font-size:10.4px}\n'), ('cards', '16 · Floating Cards', 'Unoszące się karty z cieniem i zaokrągleniem, miękki gradient tła.', '\n.page{background:linear-gradient(180deg,#f8fafc,#eef2f6)}\n.hero{background:#fff;border-radius:18px;padding:30px 32px;box-shadow:0 18px 40px rgba(15,23,42,.12)}\n.hero h1{font-size:38px}\nmain{margin-top:20px}\n.overview,.cat{background:#fff;border-radius:16px;padding:18px 20px;margin-bottom:14px;box-shadow:0 10px 26px rgba(15,23,42,.08)}\n.cat h2{color:#0f172a}\n.cat .num{display:inline;color:#cbd5e1;font-size:12px}\n'), ('rail', '17 · Vertical Rail', 'Pionowe etykiety kategorii po lewej, tekst po prawej — mocna siatka.', '\n.hero{padding-bottom:18px;border-bottom:1px solid #111827}\n.hero h1{font-size:40px}\n.overview{margin-top:20px}\n.cat{display:grid;grid-template-columns:110px 1fr;grid-template-areas:"label body" "label points";gap:0 22px;padding:18px 0;border-top:1px solid #e5e7eb}\n.cat-head{grid-area:label;justify-content:flex-start}\n.cat h2{writing-mode:vertical-rl;transform:rotate(180deg);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#9a3412;height:150px}\n.cat p{grid-area:body;margin-top:0}\n.cat .points{grid-area:points}\n.page{--x:1}\n'), ('blueprint', '18 · Blueprint', 'Techniczna siatka, monospace i numerowane adnotacje — jak dokument inżynierski.', '\n.page{font-family:\'SFMono-Regular\',Consolas,\'Liberation Mono\',monospace;background:#f8fafc;background-image:linear-gradient(#e2e8f0 1px,transparent 1px),linear-gradient(90deg,#e2e8f0 1px,transparent 1px);background-size:24px 24px}\n.hero{background:#fff;border:2px solid #0f172a;padding:24px 26px}\n.hero h1{font-size:34px;letter-spacing:-.02em}\n.kicker{color:#2563eb}\n.overview,.cat{background:rgba(255,255,255,.92);border:1px solid #94a3b8;padding:14px 16px;margin-top:14px}\n.cat h2{font-size:13px;text-transform:uppercase}\n.cat h2::before{content:"// "}\np{font-size:9.8px;line-height:1.55}\n'), ('pastel', '19 · Soft Pastel', 'Pastelowe tła kart zmieniające się per sekcja, duże zaokrąglenia.', '\n.page{background:#fefce8}\n.hero{background:#fff;border-radius:24px;padding:30px 34px;border:1px solid #fde68a}\n.hero h1{font-size:40px;color:#78350f}\n.overview{border-radius:20px;padding:18px 20px;margin-top:16px;background:#e0f2fe}\n.cats{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}\n.cat{border-radius:20px;padding:16px 18px;break-inside:avoid}\n.cat:nth-child(5n+1){background:#fce7f3}\n.cat:nth-child(5n+2){background:#dcfce7}\n.cat:nth-child(5n+3){background:#ede9fe}\n.cat:nth-child(5n+4){background:#ffedd5}\n.cat:nth-child(5n+5){background:#e0f2fe}\n.cat p{font-size:9.9px}\n.overview h2{color:#0369a1}\n'), ('executive', '20 · Executive Navy', 'Granat i złoto, szeryfowe nagłówki i formalne, cienkie linie.', '\n.page{font-family:Georgia,serif;padding:56px 62px;color:#0f172a}\n.hero{background:#0b1f3a;color:#fff;padding:34px 36px;border-radius:2px;position:relative}\n.hero::after{content:"";position:absolute;left:36px;right:36px;bottom:16px;height:1px;background:#c9a227}\n.hero h1{font-size:40px;font-weight:400;letter-spacing:.01em}\n.kicker{color:#c9a227;letter-spacing:.24em}\n.overview{margin-top:24px;padding-bottom:16px;border-bottom:1px solid #c9a227}\n.cat{margin-top:20px;padding-top:12px;border-top:1px solid #e2e8f0}\n.cat h2{font-size:17px;color:#0b1f3a;font-variant:small-caps;letter-spacing:.06em}\np{font-size:10.7px}\n.points li::marker{color:#c9a227}\nfooter{color:#94a3b8}\n'))


@dataclass(frozen=True)
class ReportTemplate:
    """One selectable report layout.

    :param slug: Stable identifier stored in ``app_settings.report.template``.
    :param name: Short label shown in the settings picker.
    :param description: One-line explanation of the layout.
    :param css: Variant stylesheet appended to the shared styles.
    """

    slug: str
    name: str
    description: str
    css: str


TEMPLATES: tuple[ReportTemplate, ...] = tuple(
    ReportTemplate(slug, name, description, css)
    for slug, name, description, css in _VARIANTS
)
TEMPLATE_SLUGS = frozenset(item.slug for item in TEMPLATES)
TEMPLATE_BY_SLUG = {item.slug: item for item in TEMPLATES}

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "general_title": "Daily intelligence brief",
        "personalized_title": "Personalized brief",
        "kicker": "{period} intelligence report",
        "overview": "Overview",
        "contents": "In this report",
        "key_points": "Key points",
        "categories": "{count} categories",
        "stories": "{count} stories",
        "page": "Page {page}",
        "footer": "Agent News · daily report",
        "preferences": "Preferences",
        "no_preferences": "no category preferences",
        "preference_badge": "Preference: {weight}/10",
    },
    "pl": {
        "general_title": "Raport dnia",
        "personalized_title": "Raport spersonalizowany",
        "kicker": "Raport {period}",
        "overview": "Podsumowanie ogólne",
        "contents": "W tym raporcie",
        "key_points": "Najważniejsze punkty",
        "categories": "Kategorie: {count}",
        "stories": "Materiały: {count}",
        "page": "Strona {page}",
        "footer": "Agent News · raport dnia",
        "preferences": "Preferencje",
        "no_preferences": "brak preferencji kategorii",
        "preference_badge": "Preferencja: {weight}/10",
    },
    "zh": {
        "general_title": "每日情报简报",
        "personalized_title": "个性化简报",
        "kicker": "{period} 情报报告",
        "overview": "总览",
        "contents": "本期内容",
        "key_points": "要点",
        "categories": "{count} 个分类",
        "stories": "{count} 条内容",
        "page": "第 {page} 页",
        "footer": "Agent News · 每日报告",
        "preferences": "偏好",
        "no_preferences": "未设置分类偏好",
        "preference_badge": "偏好: {weight}/10",
    },
}

_MONTHS = {
    "en": ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"),
    "pl": ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca",
           "sierpnia", "września", "października", "listopada", "grudnia"),
}

PRINT_CSS = """
@page{size:A4;margin:15mm 14mm 16mm;
  @bottom-center{content:"Agent News · " counter(page);font-family:Carlito;font-size:8pt;color:#94a3b8}}
html,body{background:transparent}
.page{width:auto!important;min-height:0!important;padding:0!important;margin:0!important;box-shadow:none!important}
.overview,.cat,.hero,.toc{break-inside:avoid}
footer{display:none!important}
.tpl-gradient .page{padding:6mm 4mm 0!important;background:transparent!important}
body.tpl-gradient::before{content:"";position:fixed;top:-25mm;left:-25mm;right:-25mm;bottom:-25mm;background:linear-gradient(160deg,#eef2ff 0%,#fdf2f8 100%);z-index:-1}
body.tpl-gradient{background:transparent!important}
.tpl-gradient .hero{border-radius:16px!important}
.tpl-gradient .overview,.tpl-gradient .cat,.tpl-gradient .toc{background:rgba(255,255,255,.9)!important}
.overview p:first-of-type::first-letter{float:none!important;font-size:inherit!important;
  line-height:inherit!important;padding:0!important;font-weight:inherit!important}
.tpl-sidebar .page{display:block!important}
.tpl-sidebar .rail{display:none!important}
.tpl-sidebar main{padding:20px 0 0!important}
.tpl-violetgrid .cats,.tpl-pastel .cats{display:block!important;font-size:0}
.tpl-violetgrid .cat,.tpl-pastel .cat{display:inline-block!important;width:48.7%!important;
  vertical-align:top;margin:0 1.3% 12px 0!important;font-size:10px}
.tpl-rail .cat{display:block!important}
.tpl-rail .cat-head{display:block!important}
.tpl-rail .cat h2{writing-mode:horizontal-tb!important;transform:none!important;height:auto!important}
"""

_BADGE_CSS = """
.badge{font-size:8.5px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;
  color:#2563eb;margin:2px 0 0}
.kp-label{font-size:9px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;
  color:#94a3b8;margin-top:8px}
"""


def _labels(language: str) -> dict[str, str]:
    """Return the label set for a report language.

    :param language: UI/summary language code.
    :returns: Mapping of label names to localized text.
    :rtype: dict[str, str]
    """
    return _LABELS.get(language, _LABELS["en"])


def _esc(value: object) -> str:
    """Escape text for safe HTML interpolation.

    :param value: Value converted to text.
    :returns: Escaped text.
    :rtype: str
    """
    return html.escape(str(value), quote=False)


def _format_date(moment: datetime, language: str) -> str:
    """Format the report date for a language.

    :param moment: Generation timestamp.
    :param language: UI/summary language code.
    :returns: Human readable date.
    :rtype: str
    """
    if language == "zh":
        return f"{moment.year}年{moment.month}月{moment.day}日"
    months = _MONTHS.get(language, _MONTHS["en"])
    return f"{moment.day} {months[moment.month - 1]} {moment.year}"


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


def category_preference_weights(db: Session) -> dict[str, int]:
    """Aggregate category preference weights across all users.

    :param db: Active database session.
    :returns: Category name to a capped 0-10 weight mapping.
    :rtype: dict[str, int]
    """
    rows = db.execute(
        select(Category.name, UserPreference.weight).join(
            Category, Category.id == UserPreference.category_id,
        ),
    ).all()
    weights: dict[str, int] = {}
    for name, weight in rows:
        key = str(name)
        weights[key] = min(10, weights.get(key, 0) + int(weight))
    return weights


def build_report_context(  # noqa: PLR0913
    summaries: Iterable[CategorySummary],
    period: str,
    language: str = "en",
    preferences: Mapping[str, int] | None = None,
    personalized: bool = False,
    generated_at: datetime | None = None,
) -> dict:
    """Build the template context for one report document.

    :param summaries: Rows belonging to the period.
    :param period: Summary window such as ``24h`` or ``7d``.
    :param language: Language used for labels.
    :param preferences: Category name to weight mapping.
    :param personalized: Keep only preferred categories and show weights.
    :param generated_at: Timestamp shown in the header, defaults to now (UTC).
    :returns: Template context consumed by :func:`render_report_html`.
    :rtype: dict
    """
    labels = _labels(language)
    generated = generated_at or datetime.now(UTC)
    rows = _ordered_rows(summaries, personalized, preferences)
    weights = preferences or {}
    overview_row = next((row for row in rows if row.category is None), None)
    category_rows = [row for row in rows if row.category is not None]
    sections = []
    for index, row in enumerate(category_rows, start=1):
        weight = weights.get(row.category.name, 0) if personalized else 0
        sections.append({
            "num": f"{index:02d}",
            "name": row.category.name,
            "text": row.summary_text or "",
            "points": [str(point) for point in (row.key_points or []) if str(point).strip()],
            "badge": labels["preference_badge"].format(weight=weight) if weight > 0 else "",
            "story_count": len(getattr(row, "article_ids", None) or []),
        })
    counted_rows = category_rows if personalized else rows
    stories = len({
        str(article_id)
        for row in counted_rows
        for article_id in (getattr(row, "article_ids", []) or [])
    })
    overview = None
    if overview_row is not None:
        overview = {
            "text": overview_row.summary_text or "",
            "points": [
                str(point) for point in (overview_row.key_points or []) if str(point).strip()
            ],
        }
    return {
        "brand": "Agent News",
        "kicker": labels["kicker"].format(period=period),
        "title": labels["personalized_title"] if personalized else labels["general_title"],
        "period": period,
        "generated": generated.strftime("%Y-%m-%d %H:%M UTC"),
        "date": _format_date(generated, language),
        "meta": " · ".join((
            labels["categories"].format(count=len(category_rows)),
            labels["stories"].format(count=stories),
        )),
        "preferences_line": _preference_line(preferences, labels) if personalized else "",
        "overview": overview,
        "sections": sections,
        "labels": labels,
        "footer": labels["footer"],
        "page_label": labels["page"].format(page=1),
    }


def render_report_html(  # noqa: PLR0913
    context: dict,
    template: str = DEFAULT_TEMPLATE,
    font_prefix: str = "/static/fonts/",
    print_mode: bool = False,
) -> str:
    """Render a complete HTML document for one report template.

    :param context: Context produced by :func:`build_report_context`.
    :param template: Template slug; unknown slugs fall back to the default.
    :param font_prefix: URL prefix for the bundled Carlito files.
    :param print_mode: Append A4 pagination CSS used by WeasyPrint.
    :returns: Standalone HTML document.
    :rtype: str
    """
    selected = TEMPLATE_BY_SLUG.get(template) or TEMPLATE_BY_SLUG[DEFAULT_TEMPLATE]
    labels = context["labels"]
    font_css = (
        f"@font-face{{font-family:Carlito;src:url('{font_prefix}Carlito-Regular.ttf');"
        "font-weight:400;font-style:normal}"
        f"@font-face{{font-family:Carlito;src:url('{font_prefix}Carlito-Bold.ttf');"
        "font-weight:700;font-style:normal}"
        "body{font-family:Carlito,sans-serif}"
    )
    overview = context.get("overview")
    overview_html = ""
    if overview:
        overview_html = _section_html(
            "overview", "00", labels["overview"], overview.get("text", ""),
            overview.get("points", []), labels["key_points"], "",
        )
    sections_html = "".join(
        _section_html(
            "cat", section["num"], section["name"], section["text"],
            section["points"], labels["key_points"], section["badge"],
        )
        for section in context["sections"]
    )
    preference_html = ""
    if context.get("preferences_line"):
        preference_html = f'<div class="meta">{_esc(context["preferences_line"])}</div>'
    contents_html = ""
    if selected.slug == "gradient" and context["sections"]:
        contents_items = "".join(
            f'<li><span>{_esc(section["name"])}</span>'
            f'<span class="count">{_esc(labels["stories"].format(count=section["story_count"]))}</span></li>'
            for section in context["sections"]
        )
        contents_html = (
            f'<section class="toc"><h2>{_esc(labels["contents"])}</h2>'
            f"<ol>{contents_items}</ol></section>"
        )
    print_css = PRINT_CSS if print_mode else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{_esc(selected.name)}</title>
<style>{_SHARED_CSS}{_BADGE_CSS}{font_css}{selected.css}{print_css}</style></head>
<body class="tpl-{selected.slug}"><div class="page">
  <header class="hero">
    <div class="hero-top"><span class="brand">{_esc(context["brand"])}</span><span class="kicker">{_esc(context["kicker"])}</span></div>
    <h1>{_esc(context["title"])}</h1>
    <div class="meta">{_esc(context["date"])} · {_esc(context["meta"])}</div>
    {preference_html}
  </header>
  <aside class="rail"><h3>Sections</h3><ul>{''.join(f'<li>{_esc(s["name"])}</li>' for s in context["sections"])}</ul></aside>
  <main>
    {overview_html}
    {contents_html}
    <div class="cats">{sections_html}</div>
  </main>
  <footer><span>{_esc(context["footer"])}</span><span>{_esc(context["page_label"])}</span></footer>
</div></body></html>"""


def _section_html(  # noqa: PLR0913
    css_class: str,
    number: str,
    heading: str,
    text: str,
    points: list[str],
    points_label: str,
    badge: str,
) -> str:
    """Render one overview or category card.

    :param css_class: ``overview`` or ``cat``.
    :param number: Two-digit section number.
    :param heading: Section title.
    :param text: Summary body.
    :param points: Key points.
    :param points_label: Localized "key points" label.
    :param badge: Optional preference badge text.
    :returns: HTML fragment.
    :rtype: str
    """
    badge_html = f'<div class="badge">{_esc(badge)}</div>' if badge else ""
    body = _esc(text).replace("\n", "<br/>")
    points_html = ""
    if points:
        items = "".join(f"<li>{_esc(point)}</li>" for point in points)
        points_html = f'<div class="kp-label">{_esc(points_label)}</div><ul class="points">{items}</ul>'
    return (
        f'<article class="{css_class}">'
        f'<div class="cat-head"><span class="num">{_esc(number)}</span><h2>{_esc(heading)}</h2></div>'
        f"{badge_html}<p>{body}</p>{points_html}</article>"
    )


