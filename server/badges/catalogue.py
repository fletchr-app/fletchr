import json
from functools import cache
from pathlib import Path

from django.conf import settings


@cache
def _load():
    with open(Path(settings.SHARED_DIR) / "badges.json", encoding="utf-8") as f:
        return json.load(f)


def icons() -> list[str]:
    """The icons a badge can have: Ionicons names, the same list the app shows."""
    return _load()["icons"]


def colors() -> list[str]:
    """The colours a badge can have; the app has each in a light and a dark variant."""
    return _load()["colors"]
