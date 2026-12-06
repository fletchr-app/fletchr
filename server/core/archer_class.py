"""The archer's class for the current season (#230), from shared/archer-classes.json: calculated from the date of birth,
gender, bow types and association, so a new season needs no job. A coach may set another class for one season
(`ClassOverride`). specs/design/archer-class.md"""

import json
import logging
from datetime import date
from functools import cache
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import associations

logger = logging.getLogger(__name__)
_warned: set[str] = set()


@cache
def load() -> dict[str, dict]:
    with open(Path(settings.SHARED_DIR) / "archer-classes.json", encoding="utf-8") as f:
        return {t["key"]: t for t in json.load(f)["tables"]}


def table_for(association_keys) -> dict:
    """DSB for an archer with a DSB association (also a state association), World Archery for everybody else."""
    if any(associations.umbrella(key) == "dsb" for key in association_keys):
        return load()["dsb"]
    return load()["wa"]


def season_of(table, day: date) -> int:
    """The season `day` falls in, named by its year: the DSB sport year 2027 starts on 01.10.2026."""
    month, dom = table["season_start"]
    starts_early = (month, dom) != (1, 1) and (day.month, day.day) >= (month, dom)
    return day.year + 1 if starts_early else day.year


def is_valid_for(table, season: int) -> bool:
    first, last = table["seasons"]
    return first <= season and (last is None or season <= last)


def class_for_age(table, age: int) -> dict | None:
    for c in table["classes"]:
        if (c["min"] is None or age >= c["min"]) and (c["max"] is None or age <= c["max"]):
            return c
    return None


def find(table, key: str) -> dict | None:
    return next((c for c in table["classes"] if c["key"] == key), None)


def describe(table, cls, gender: str, bow_types) -> dict:
    """Name and, with a gender, the class number per bow type (DSB; WA has none, longbow and traditional neither)."""
    named = cls.get(gender) if gender else None
    offsets = table["bow_offsets"] or {}
    bows = [
        {"bow_type": t, "number": named["number"] + offsets[t] if named and "number" in named and t in offsets else None}
        for t in bow_types
    ]
    return {"key": cls["key"], "name": named["name"] if named else cls["name"], "bows": bows}


def current(user, day: date | None = None) -> dict | None:
    """The class of `user` in the season of `day` (today): the coach's override if there is one, else the suggestion.
    None without a table for the season, or without an override and a date of birth or an age that has a class."""
    profile = user.profile
    table = table_for(a.association for a in user.affiliations.all())
    season = season_of(table, day or timezone.localdate())
    if not is_valid_for(table, season):
        if table["key"] not in _warned:
            _warned.add(table["key"])
            logger.warning("The archer class table %s has no season %s: update shared/archer-classes.json", table["key"], season)
        return None
    born = profile.date_of_birth
    suggested = class_for_age(table, season - born.year) if born else None
    override = user.class_overrides.filter(table=table["key"], season=season).select_related("set_by__profile").first()
    chosen = find(table, override.class_key) if override else None
    cls = chosen or suggested
    if cls is None:
        return None
    from .models import display_name

    return {
        "table": table["key"],
        "season": season,
        **describe(table, cls, profile.gender, profile.bow_types),
        "suggested_key": suggested and suggested["key"],
        "overridden": chosen is not None,
        "set_by": (override.set_by and display_name(override.set_by)) if chosen else None,
        "set_at": override.set_at if chosen else None,
    }
