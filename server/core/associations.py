"""The archery associations an archer can belong to, from shared/associations.json (also read by the app)."""

import json
from functools import cache
from pathlib import Path

from django.conf import settings


@cache
def load() -> dict[str, dict]:
    with open(Path(settings.SHARED_DIR) / "associations.json", encoding="utf-8") as f:
        return {a["key"]: a for a in json.load(f)["associations"]}


def is_known(key: str) -> bool:
    return key in load()


def umbrella(key: str) -> str | None:
    """The umbrella association of `key` (`dsb` for a DSB state association), None for an unknown key."""
    entry = load().get(key)
    return entry and entry["umbrella"]
