"""Static guards that keep user-controlled data out of raw HTML sinks."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.ui.templates import safe_url

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "app" / "ui" / "templates"
STATIC_JS = ROOT / "app" / "static" / "js"

FORBIDDEN_TOKENS = ("insertAdjacentHTML", "document.write", "eval(")
INNER_HTML_ASSIGNMENT = re.compile(r"\.innerHTML\s*=\s*(.+)$")
SAFE_FILTER = re.compile(r"\|safe(?![\w])")


def _frontend_files() -> Iterator[Path]:
    """Yield every template and JavaScript file that renders markup."""
    yield from sorted(TEMPLATES.rglob("*.html"))
    if STATIC_JS.exists():
        yield from sorted(STATIC_JS.rglob("*.js"))


@pytest.mark.parametrize("path", list(_frontend_files()), ids=lambda path: path.name)
def test_no_unescaped_inner_html(path: Path) -> None:
    """Reject ``innerHTML`` assignments built from unescaped template literals."""
    violations = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for token in FORBIDDEN_TOKENS:
            if token in line:
                violations.append(f"{path}:{lineno}: forbidden sink {token}")
        match = INNER_HTML_ASSIGNMENT.search(line)
        if not match:
            continue
        right_hand_side = match.group(1).strip()
        if "html`" in right_hand_side or right_hand_side.startswith(("'", '"')):
            continue
        if "`" in right_hand_side or "${" in right_hand_side:
            violations.append(f"{path}:{lineno}: innerHTML with unescaped template literal")
    assert not violations, "\n".join(violations)


def test_no_jinja_safe_filter() -> None:
    """Keep autoescaping enabled for every template expression."""
    violations = [
        f"{path}:{lineno}"
        for path in TEMPLATES.rglob("*.html")
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if SAFE_FILTER.search(line)
    ]
    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://example.com/news", "https://example.com/news"),
        ("http://example.com", "http://example.com"),
        ("javascript:alert(1)", "#"),
        ("data:text/html;base64,PHNjcmlwdD4=", "#"),
        ("//example.com", "#"),
        ("", "#"),
        (None, "#"),
    ],
)
def test_safe_url(value: object, expected: str) -> None:
    """Allow only absolute HTTP(S) URLs in rendered links."""
    assert safe_url(value) == expected


def test_navigation_uses_full_page_loads() -> None:
    """Keep page scripts executing by avoiding partial main-content swaps."""
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert 'hx-target="#main-content"' not in base
    assert 'hx-select="#main-content"' not in base
