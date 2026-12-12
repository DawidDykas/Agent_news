"""Lazy task-module exports that avoid importing optional AI dependencies eagerly."""

import importlib

# Lazy imports to avoid SSL issues with optional AI dependencies
__all__ = ["fetch", "health", "ai"]


def __getattr__(name: str):
    """Import a task module on first attribute access.

    :param name: Requested module name.
    :returns: Imported task module.
    :rtype: module
    :raises AttributeError: If the name is unknown.
    """
    if name in __all__:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(f"module 'app.workers.tasks' has no attribute '{name}'")
