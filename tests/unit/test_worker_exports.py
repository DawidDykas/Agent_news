"""Tests for the lazy task-module package exports."""

import pytest

from app.workers import tasks


@pytest.mark.parametrize("name", ["ai", "fetch", "health"])
def test_lazy_task_module_import(name: str) -> None:
    module = getattr(tasks, name)

    assert module.__name__ == f"app.workers.tasks.{name}"


def test_unknown_attribute_raises() -> None:
    with pytest.raises(AttributeError):
        tasks.missing  # noqa: B018
