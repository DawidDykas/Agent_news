"""Server-side translation catalogue behaviour."""

import json

import pytest

from app.ui.i18n import LOCALES_DIR, SUPPORTED_LANGUAGES, normalize_language, translate_text


def _catalog(language: str) -> dict[str, str]:
    return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_supported_language_is_preserved(language: str) -> None:
    """Return known language codes unchanged."""
    assert normalize_language(language) == language


@pytest.mark.parametrize("value", ["de", "", None, 42])
def test_unknown_language_falls_back_to_english(value: object) -> None:
    """Fall back to English for unsupported values."""
    assert normalize_language(value) == "en"


def test_english_catalog_translates_navigation() -> None:
    """Translate a known navigation label."""
    assert translate_text("Przegląd", "en") == "Overview"


def test_chinese_catalog_translates_navigation() -> None:
    """Translate a known navigation label into Chinese."""
    assert translate_text("Przegląd", "zh") == "概览"


def test_polish_is_the_source_language() -> None:
    """Keep Polish text unchanged."""
    assert translate_text("Przegląd", "pl") == "Przegląd"


def test_unknown_text_falls_back_to_source() -> None:
    """Return the source text when no entry exists."""
    assert translate_text("Nieznany tekst", "en") == "Nieznany tekst"


def test_dynamic_pattern_is_translated() -> None:
    """Apply dynamic patterns used for status messages."""
    assert translate_text("Błąd: timeout", "en") == "Error: timeout"


def test_catalogues_share_the_same_keys() -> None:
    """Keep the English and Chinese catalogues in sync."""
    language_names = {"English", "Polski", "中文"}
    assert set(_catalog("en")) - language_names == set(_catalog("zh")) - language_names
