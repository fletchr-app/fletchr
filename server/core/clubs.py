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

from .models import Club, TeamMember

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


def merge(kept: Club, others):
    """Move the rows of `others` to `kept` and delete them. A row that would be the same association and club twice for
    one person is deleted (the person has it already)."""
    from .models import Affiliation

    for club in others:
        for row in Affiliation.objects.filter(club=club):
            if Affiliation.objects.filter(user_id=row.user_id, association=row.association, club=kept).exists():
                row.delete()
            else:
                row.club = kept
                row.save(update_fields=["club"])
        club.delete()
