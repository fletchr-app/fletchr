"""Which achievements a user's sessions earn (specs/design/achievements.md).

Everything is worked out from all of the user's sessions at once, oldest first, so the answer does not depend on the order
in which sessions or ends arrive: two aggregate queries, a few thousand rows at most. Stored achievements are never taken
back; `award` only adds what is missing. The functions take the model classes, so the data migration can pass its own."""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Count, Q, Sum
from django.utils import timezone

from targets.catalogue import load_faces

from . import catalogue


@dataclass
class Row:
    """One session with at least one arrow."""

    id: object
    started_at: datetime
    competition: bool
    arrows: int
    golds: int
    tens: int
    xs: int


def wa_faces() -> list[str]:
    """First hits count on WA faces only, not on field or blank faces."""
    return [f["slug"] for f in load_faces() if f.get("kind") == "wa"]


def rows(user_id, Session=None) -> list[Row]:
    """The user's sessions with at least one arrow (plotted, typed or volume), oldest first."""
    if Session is None:
        from training.models import TrainingSession as Session
    wa = wa_faces()
    hit = Q(ends__face__in=wa, ends__shots__is_miss=False)
    mine = Session.objects.filter(owner_id=user_id)
    shots = mine.annotate(
        shots=Count("ends__shots", distinct=True),
        golds=Count("ends__shots", filter=hit & Q(ends__shots__value__gte=9), distinct=True),
        tens=Count("ends__shots", filter=hit & Q(ends__shots__value__gte=10), distinct=True),
        xs=Count("ends__shots", filter=hit & Q(ends__shots__is_x=True), distinct=True),
    ).values_list("id", "started_at", "type", "shots", "golds", "tens", "xs")
    volume = dict(mine.annotate(arrows=Sum("volume_entries__arrow_count")).filter(arrows__gt=0).values_list("id", "arrows"))
    out = [
        Row(pk, started, kind == "competition", n + (volume.get(pk) or 0), golds, tens, xs)
        for pk, started, kind, n, golds, tens, xs in shots
    ]
    return sorted((r for r in out if r.arrows > 0), key=lambda r: (r.started_at, str(r.id)))


def earned(rows: list[Row]) -> dict[str, Row]:
    """Each achievement the sessions earn, with the session that reached it first."""
    out: dict[str, Row] = {}

    def reach(group, step, row):
        out.setdefault(catalogue.key(group, step), row)

    gap = catalogue.streak_gap()
    sessions = arrows = tournaments = 0
    chain_start = previous = None
    for row in rows:
        sessions += 1
        arrows += row.arrows
        tournaments += row.competition
        for step in catalogue.steps("sessions"):
            if sessions >= step:
                reach("sessions", step, row)
        for step in catalogue.steps("arrows"):
            if arrows >= step:
                reach("arrows", step, row)
        for step in catalogue.steps("tournaments"):
            if tournaments >= step:
                reach("tournaments", step, row)
        for step, count in (("gold", row.golds), ("ten", row.tens), ("x", row.xs)):
            if count:
                reach("first", step, row)
        if previous is None or row.started_at - previous > gap:
            chain_start = row.started_at
        previous = row.started_at
        for step in catalogue.steps("streak"):
            if (row.started_at - chain_start).days >= step:
                reach("streak", step, row)
    return out


def award(user_id, Session=None, Achievement=None) -> list:
    """Store the achievements the user's sessions earn and does not have yet. Returns the new ones."""
    if Achievement is None:
        from .models import Achievement
    have = set(Achievement.objects.filter(user_id=user_id).values_list("key", flat=True))
    new = [
        Achievement(user_id=user_id, key=key, session_id=row.id, reached_at=row.started_at)
        for key, row in earned(rows(user_id, Session)).items()
        if key not in have
    ]
    Achievement.objects.bulk_create(new, ignore_conflicts=True)  # two uploads at once: the first one wins
    return new


def progress(user_id, now=None) -> dict:
    """Where the user stands in each counting group, and the running streak (0 days once the break is too long)."""
    found = rows(user_id)
    now = now or timezone.now()
    gap = catalogue.streak_gap()
    since = last = None
    for row in found:
        if last is None or row.started_at - last > gap:
            since = row.started_at
        last = row.started_at
    running = last is not None and now - last <= gap
    return {
        "sessions": len(found),
        "arrows": sum(r.arrows for r in found),
        "tournaments": sum(r.competition for r in found),
        "streak_days": (last - since).days if running else 0,
        "streak_since": since if running else None,
        "streak_last": last if running else None,
    }
