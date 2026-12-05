"""Shared Jinja2 template environment."""

from pathlib import Path
from urllib.parse import urlparse

from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))


def safe_url(value: object, default: str = "#") -> str:
    """Return the URL only when it uses an ``http`` or ``https`` scheme.

    Article and source URLs come from third-party feeds, so ``javascript:`` or
    ``data:`` links must never reach an ``href`` attribute.

    :param value: Candidate URL.
    :param default: Fallback used for missing or unsupported values.
    :returns: The original URL or ``default``.
    :rtype: str
    """
    if not isinstance(value, str):
        return default
    candidate = value.strip()
    parsed = urlparse(candidate)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return candidate
    return default


templates.env.filters["safe_url"] = safe_url
