"""Offset/limit pagination parameters and response container."""

from typing import TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    """Offset/limit pagination parameters.

    :param limit: Maximum items per page.
    :param offset: Number of items to skip.
    """

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @property
    def page(self) -> int:
        """Return the one-based page number.

        :returns: Current page number.
        :rtype: int
        """
        return (self.offset // self.limit) + 1 if self.limit else 1


class Page[T](BaseModel):
    """Generic paginated response container.

    :param items: Items on the current page.
    :param total: Total number of matching items.
    :param limit: Maximum items per page.
    :param offset: Number of items skipped.
    """

    items: list[T]
    total: int
    limit: int
    offset: int

    @property
    def page(self) -> int:
        """Return the one-based page number.

        :returns: Current page number.
        :rtype: int
        """
        return (self.offset // self.limit) + 1 if self.limit else 1

    @property
    def pages(self) -> int:
        """Return the total number of pages.

        :returns: Page count; zero when ``limit`` is zero.
        :rtype: int
        """
        if self.limit == 0:
            return 0
        return (self.total + self.limit - 1) // self.limit

    @property
    def has_next(self) -> bool:
        """Report whether another page follows.

        :returns: ``True`` when more items exist.
        :rtype: bool
        """
        return self.offset + self.limit < self.total

    @property
    def has_prev(self) -> bool:
        """Report whether a previous page exists.

        :returns: ``True`` when the offset is greater than zero.
        :rtype: bool
        """
        return self.offset > 0
