"""Server-side translation catalogue for the Jinja2 UI.

Polish is the source language, so missing entries fall back to the original
text. The English and Chinese catalogues mirror the former client-side
dictionaries that lived in ``base.html``.
"""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from jinja2 import pass_context

SUPPORTED_LANGUAGES = ("en", "pl", "zh")
DEFAULT_LANGUAGE = "en"
LOCALES_DIR = Path(__file__).parent / "locales"

_FLAG_MAP = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}


def normalize_language(value: object) -> str:
    """Return a supported language code.

    :param value: Candidate language code.
    :returns: The code when supported, otherwise ``en``.
    :rtype: str
    """
    return value if isinstance(value, str) and value in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


@lru_cache
def _catalog(language: str) -> dict[str, str]:
    """Load and cache the translation catalogue for a language.

    :param language: Supported language code.
    :returns: Mapping of source text to translated text.
    :rtype: dict[str, str]
    """
    if language == "pl":
        return {}
    path = LOCALES_DIR / f"{language}.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def _patterns(language: str) -> tuple[tuple[re.Pattern[str], str], ...]:
    """Compile the dynamic translation patterns for a language.

    :param language: Supported language code.
    :returns: Compiled pattern and replacement pairs.
    :rtype: tuple[tuple[re.Pattern[str], str], ...]
    """
    path = LOCALES_DIR / "patterns.json"
    if not path.exists():
        return ()
    raw: dict[str, list[dict[str, str]]] = json.loads(path.read_text(encoding="utf-8"))
    compiled = []
    for entry in raw.get(language, []):
        flags = 0
        for flag in entry.get("flags", ""):
            flags |= _FLAG_MAP.get(flag, 0)
        replacement = re.sub(r"\$(\d+)", r"\\\1", entry["replacement"])
        compiled.append((re.compile(entry["pattern"], flags), replacement))
    return tuple(compiled)


def translate_text(text: str, language: str = DEFAULT_LANGUAGE) -> str:
    """Translate a source string into the requested language.

    :param text: Polish source text.
    :param language: Target language code.
    :returns: Translated text, or the source text when no entry exists.
    :rtype: str
    """
    language = normalize_language(language)
    if language == "pl":
        return text
    catalog = _catalog(language)
    if text in catalog:
        return catalog[text]
    for pattern, replacement in _patterns(language):
        if pattern.search(text):
            return pattern.sub(replacement, text)
    return text


@pass_context
def translate(context: dict[str, Any], text: str, **params: object) -> str:
    """Jinja global that translates using the template's ``lang`` value.

    :param context: Jinja render context.
    :param text: Polish source text.
    :param params: Optional ``str.format`` arguments for dynamic strings.
    :returns: Translated text.
    :rtype: str
    """
    translated = translate_text(text, normalize_language(context.get("lang")))
    if params:
        return translated.format(**params)
    return translated


def catalog_for(language: object) -> dict[str, str]:
    """Return the translation catalogue for a language.

    :param language: Candidate language code.
    :returns: Source-to-translation mapping; empty for Polish.
    :rtype: dict[str, str]
    """
    return dict(_catalog(normalize_language(language)))


@pass_context
def translation_catalog(context: dict[str, Any]) -> dict[str, str]:
    """Jinja global exposing the catalogue to the client-side helper.

    :param context: Jinja render context.
    :returns: Catalogue for the active language.
    :rtype: dict[str, str]
    """
    return catalog_for(context.get("lang"))
