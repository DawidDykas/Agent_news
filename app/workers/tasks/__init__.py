# Lazy imports to avoid SSL issues with optional AI dependencies
__all__ = ["fetch", "health", "ai"]

def __getattr__(name: str):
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