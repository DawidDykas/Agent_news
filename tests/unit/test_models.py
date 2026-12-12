"""Model metadata tests for the category lookup indexes."""

from sqlalchemy import Table

from app.db.models import ArticleCategory, UserPreference


def _index_names(table: Table) -> set[str]:
    return {index.name for index in table.indexes}


def test_article_categories_indexed_by_category() -> None:
    table = ArticleCategory.__table__
    assert "ix_article_categories_category_id" in _index_names(table)


def test_user_preferences_indexed_by_category() -> None:
    table = UserPreference.__table__
    assert "ix_user_preferences_category_id" in _index_names(table)
