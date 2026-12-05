"""Shared Jinja2 template environment."""

from fastapi.templating import Jinja2Templates
from pathlib import Path

templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "ui" / "templates"))