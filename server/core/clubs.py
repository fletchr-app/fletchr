"""The list of clubs (#229): who finds which club, the search, and similar names when somebody makes a new one.

The search runs in Python over the clubs the viewer may see: SQLite compares case only for ASCII ("Ö" and "ö" differ)
and has no similarity search, and the list stays small (hundreds to a few thousand clubs)."""

import json
import re
import unicodedata
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

from django.conf import settings
from django.db.models import Q

from push import notify

from .models import MAX_AFFILIATIONS, Affiliation, Club, Role, TeamMember

MAX_RESULTS = 20
SIMILAR = 0.8  # SequenceMatcher ratio of two normalised names from which they count as "did you mean"

# Words that say "a club" and are left out when two names are compared: "BSV Göttingen e.V." and "BSV Göttingen" are one.
_NOISE = re.compile(r"\b(e\s?v|ev)\b")


@cache
def countries() -> frozenset[str]:
    with open(Path(settings.SHARED_DIR) / "countries.json", encoding="utf-8") as f:
        return frozenset(json.load(f)["countries"])


def fold(text: str) -> str:
    """Lower case without accents, for the search: "Göttingen" finds "gottingen" and "GÖTTINGEN"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


_SPELLED_OUT = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def spellings(text: str) -> set[str]:
    """`text` folded, and with the German umlauts written out: "Göttingen" is found by "gött", "gott" and "goett"."""
    return {fold(text), fold(text.casefold().translate(_SPELLED_OUT))}


def normalise(name: str) -> str:
    """A club name as it is compared with others: umlauts written out, folded, without punctuation and "e.V."
    ("BSV Göttingen e.V." and "bsv goettingen" are the same)."""
    words = re.sub(r"[^\w]+", " ", fold(name.casefold().translate(_SPELLED_OUT)))
    return " ".join(_NOISE.sub(" ", words).split())


def visible_to(user):
    """Clubs `user` may choose: the confirmed ones, and unconfirmed ones made by themselves or by somebody who shares a
    team with them (any role)."""
    teams = TeamMember.objects.filter(user=user).values("team")
    circle = TeamMember.objects.filter(team__in=teams).values("user")
    return Club.objects.filter(Q(confirmed=True) | Q(created_by=user) | Q(created_by__in=circle))


def _close(typed: str, name: str) -> bool:
    """A typo of the whole name, or of one of its words ("Bogensprt" for "Bogensport Hamburg")."""
    return any(SequenceMatcher(None, typed, part).ratio() >= SIMILAR for part in [name, *name.split()])


def search(user, query: str):
    """Clubs `user` may choose whose name or town contains `query` (2 characters at least), names that start with it
    first, then the rest by name; similar names (a typo) at the end. At most MAX_RESULTS."""
    typed = query.strip()
    if len(typed) < 2:
        return []
    queries = spellings(typed)
    starts, contains, close = [], [], []
    for club in visible_to(user).only("id", "name", "town", "country", "confirmed", "created_by_id", "associations"):
        names, towns = spellings(club.name), spellings(club.town)
        if any(n.startswith(q) or any(w.startswith(q) for w in n.split()) for n in names for q in queries):
            starts.append(club)
        elif any(q in n for n in names | towns for q in queries):
            contains.append(club)
        elif len(typed) >= 4 and _close(normalise(typed), normalise(club.name)):
            close.append(club)
    by_name = lambda c: (fold(c.name), fold(c.town))  # noqa: E731
    return (sorted(starts, key=by_name) + sorted(contains, key=by_name) + sorted(close, key=by_name))[:MAX_RESULTS]


def similar(user, name: str, country: str):
    """Clubs `user` may choose in `country` whose name is the same or close to `name`: "Did you mean ...?"."""
    wanted = normalise(name)
    found = []
    for club in visible_to(user).filter(country=country):
        theirs = normalise(club.name)
        if theirs == wanted or SequenceMatcher(None, wanted, theirs).ratio() >= SIMILAR:
            found.append(club)
    return sorted(found, key=lambda c: (normalise(c.name) != wanted, fold(c.name), fold(c.town)))[:MAX_RESULTS]


def same(user, name: str, country: str, town: str):
    """A club `user` may choose with the same name (normalised), country and town, or None: never made twice."""
    wanted, place = normalise(name), normalise(town)
    return next((c for c in visible_to(user).filter(country=country) if normalise(c.name) == wanted and normalise(c.town) == place), None)


def may_choose(user, club_id, keep=()):
    """Whether `user` may put the club in a row: a club they find in the search, or one in `keep` (the club a row has
    already, chosen by somebody else before)."""
    return club_id in keep or visible_to(user).filter(pk=club_id).exists()


def _move_rows(rows, new: Club):
    """Give `rows` the club `new`, association and licence number unchanged. A row that would be the same association and
    club twice for one person is deleted (the person has it already)."""
    for row in rows:
        if Affiliation.objects.filter(user_id=row.user_id, association=row.association, club=new).exists():
            row.delete()
        else:
            row.club = new
            row.save(update_fields=["club"])


def merge(kept: Club, others):
    """Move the rows and teams of `others` to `kept` and delete them. No notification: the club is the same, only its
    entry in the list changes."""
    from .models import Team

    for club in others:
        _move_rows(Affiliation.objects.filter(club=club), kept)
        Team.objects.filter(club=club).update(club=kept)
        club.delete()


# The team's club (#229, part 2). A row that comes from the team is an ordinary row: the archer may change or delete it.


def add_rows(club: Club, user_ids):
    """A row with `club` for each person in `user_ids` who has none with it and room for one more (MAX_AFFILIATIONS),
    at the end of their rows. Its association is the club's when the club has exactly one, else empty."""
    association = club.associations[0] if len(club.associations) == 1 else ""
    for user_id in user_ids:
        rows = Affiliation.objects.filter(user_id=user_id)
        if rows.filter(club=club).exists() or rows.count() >= MAX_AFFILIATIONS:
            continue
        last = rows.order_by("-position").values_list("position", flat=True).first()
        Affiliation.objects.create(user_id=user_id, position=0 if last is None else last + 1, association=association, club=club)


def archers_of(team):
    return TeamMember.objects.filter(team=team, role=Role.ARCHER).values_list("user_id", flat=True)


def joined(team, user, role):
    """Somebody joined `team`: an archer gets a row with the team's club."""
    if team.club_id is not None and role == Role.ARCHER:
        add_rows(team.club, [user.pk])


def holders(team, club):
    """The archers of `team` with a row with `club` who may move to the team's new club: not those in another team that
    still has `club` (that membership stands)."""
    if club is None:
        return TeamMember.objects.none()
    elsewhere = TeamMember.objects.filter(team__club=club).exclude(team=team).values("user")
    return (
        TeamMember.objects.filter(team=team, role=Role.ARCHER, user__affiliations__club=club)
        .exclude(user__in=elsewhere)
        .select_related("user__profile")
        .distinct()
    )


def change_team_club(team, new: Club | None, move=()):
    """Set the team's club. The first club gives every archer a row with it. A change moves the rows of the archers in
    `move` (only those `holders` lists) from the old club to the new one and tells them; the others keep theirs. Taking
    the club away changes no row."""
    old = team.club
    if old == new:
        return
    team.club = new
    team.save(update_fields=["club"])
    if new is None:
        return
    if old is None:
        add_rows(new, archers_of(team))
        return
    moved = set(holders(team, old).filter(user_id__in=list(move)).values_list("user_id", flat=True))
    _move_rows(Affiliation.objects.filter(user_id__in=moved, club=old), new)
    for user_id in moved:
        notify.club_changed(user_id, team)
