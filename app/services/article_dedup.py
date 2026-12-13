"""Title-based duplicate detection for incoming articles."""

import re
import unicodedata
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Article

TITLE_DEDUP_WINDOW_DAYS = 7
TITLE_DEDUP_THRESHOLD = 0.85
_WHITESPACE = re.compile(r"\s+")
_NUMBER = re.compile(r"\d+")


def normalize_title(title: str) -> str:
    """Normalize a title for duplicate comparison.

    Case, punctuation and spacing differences are ignored, while letters and
    digits remain significant.

    :param title: Article title.
    :returns: Normalized comparison key; empty for a blank title.
    :rtype: str
    """
    text = unicodedata.normalize("NFKC", title).casefold()
    text = "".join(character if character.isalnum() else " " for character in text)
    return _WHITESPACE.sub(" ", text).strip()


def title_similarity(left: str, right: str) -> float:
    """Estimate the probability that two titles describe the same story.

    The score blends character-level sequence similarity with token overlap.
    Titles whose numeric tokens differ are capped below the duplicate
    threshold so date-stamped posts such as "Fragments: September 24" and
    "Fragments: September 29" are not merged.

    :param left: First title.
    :param right: Second title.
    :returns: Similarity score in the range 0.0 to 1.0.
    :rtype: float
    """
    normalized_left = normalize_title(left)
    normalized_right = normalize_title(right)
    if normalized_left == normalized_right:
        return 1.0 if normalized_left else 0.0
    if not normalized_left or not normalized_right:
        return 0.0

    sequence = SequenceMatcher(None, normalized_left, normalized_right).ratio()
    left_tokens = set(normalized_left.split())
    right_tokens = set(normalized_right.split())
    union = left_tokens | right_tokens
    jaccard = len(left_tokens & right_tokens) / len(union) if union else 0.0
    score = 0.65 * sequence + 0.35 * jaccard

    left_numbers = set(_NUMBER.findall(normalized_left))
    right_numbers = set(_NUMBER.findall(normalized_right))
    if left_numbers and right_numbers and left_numbers != right_numbers:
        score = min(score, TITLE_DEDUP_THRESHOLD - 0.01)
    return round(score, 4)


def find_duplicate_article(
    db: Session,
    title: str,
    *,
    now: datetime | None = None,
) -> tuple[Article | None, float]:
    """Return a recent article that likely describes the same story.

    :param db: Active database session.
    :param title: Candidate article title.
    :param now: Optional comparison instant, defaults to the current UTC time.
    :returns: Best matching article and its similarity probability; ``None``
        and ``0.0`` when no article reaches the threshold.
    :rtype: tuple[Article | None, float]
    """
    if not normalize_title(title):
        return None, 0.0

    reference = now or datetime.now(UTC)
    window_start = reference - timedelta(days=TITLE_DEDUP_WINDOW_DAYS)
    candidates = db.execute(
        select(Article.id, Article.title)
        .where(Article.fetched_at >= window_start)
        .order_by(Article.fetched_at.desc()),
    ).all()

    best_id = None
    best_score = 0.0
    for article_id, candidate_title in candidates:
        score = title_similarity(title, candidate_title)
        if score > best_score:
            best_id = article_id
            best_score = score
    if best_id is None or best_score < TITLE_DEDUP_THRESHOLD:
        return None, 0.0
    return db.get(Article, best_id), best_score
