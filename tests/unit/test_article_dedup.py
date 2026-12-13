"""Unit tests for title normalization and similarity."""

from app.services.article_dedup import (
    TITLE_DEDUP_THRESHOLD,
    normalize_title,
    title_similarity,
)


def test_normalize_title_ignores_case_punctuation_and_spacing() -> None:
    assert normalize_title("  Leaders, Gather — in MIAMI! ") == "leaders gather in miami"
    assert normalize_title("   ") == ""


def test_identical_titles_score_one() -> None:
    assert title_similarity("Leaders Gather in Miami", "leaders gather in miami!") == 1.0


def test_paraphrase_reaches_duplicate_threshold() -> None:
    score = title_similarity(
        "Trump & Xi to Dine After G20, Trump Rails About Rates, More",
        "Trump & Xi Will Dine After G20, Trump Rails About Rates, More",
    )
    assert score >= TITLE_DEDUP_THRESHOLD


def test_different_dates_stay_below_threshold() -> None:
    score = title_similarity("Fragments: September 24", "Fragments: September 29")
    assert score < TITLE_DEDUP_THRESHOLD


def test_different_stories_score_low() -> None:
    score = title_similarity(
        "Apple launches a new AI chip",
        "OpenAI releases a new coding model",
    )
    assert score < TITLE_DEDUP_THRESHOLD
