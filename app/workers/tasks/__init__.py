"""Lazy task-module exports that avoid importing optional AI dependencies eagerly."""

# Lazy imports to avoid SSL issues with optional AI dependencies
__all__ = ["fetch", "health", "ai"]

def __getattr__(name: str):
    """Import a task module on first attribute access.

    :param name: Requested module name.
    :returns: Imported task module.
    :rtype: module
    :raises AttributeError: If the name is unknown.
    """
    if name == "fetch":
        from app.workers.tasks import fetch
        return fetch
    elif name == "health":
        from app.workers.tasks import health
        return health
    elif name == "ai":
        from app.workers.tasks import ai
        return ai
    raise AttributeError(f"module 'app.workers.tasks' has no attribute '{name}'")