import json
from datetime import timedelta
from functools import cache
from pathlib import Path

from django.conf import settings


@cache
def _load():
    with open(Path(settings.SHARED_DIR) / "achievements.json", encoding="utf-8") as f:
        return json.load(f)


def groups() -> list[dict]:
    """The groups of shared/achievements.json, each with its steps in order."""
    return _load()["groups"]


def steps(group: str) -> list:
    return next(g["steps"] for g in groups() if g["key"] == group)


def key(group: str, step) -> str:
    return f"{group}_{step}"


def keys() -> list[str]:
    """Every achievement there is, in the order of the catalogue."""
    return [key(g["key"], s) for g in groups() for s in g["steps"]]


def streak_gap() -> timedelta:
    """The longest break between two sessions that keeps a streak going."""
    return timedelta(hours=_load()["streak_gap_hours"])
