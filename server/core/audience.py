"""The ordered scale of who may see something. The order is defined here and nowhere else: code compares levels
through `at_least`, never by listing values. `core.access` re-exports these (this module has no model imports, so
models can take their choices from it)."""

AUDIENCES = ("me", "coaches", "team", "friends", "everyone")
# Only these are accepted by the serializers until the wider levels are built. `team` and `friends` reach the feed (#77);
# `everyone` waits for a place to browse sessions of everyone.
ACCEPTED = ("me", "coaches", "team", "friends")
DEFAULT = "coaches"
# Who sees a person's name and picture (`Profile.visibility`). `everyone` makes them findable by name; friends see the
# name whatever the level (specs/design/friends.md), so `friends` is no choice here.
PROFILE_ACCEPTED = ("me", "coaches", "team", "everyone")
# The widest an archer under 18 may choose (specs/design/friends.md, until the legal review #63).
MINOR_MAX = "friends"
MINOR_PROFILE_MAX = "team"
PROFILE_DEFAULT = "team"


def at_least(level):
    """The levels from `level` up: who is included when something is shared at `level` or wider."""
    return AUDIENCES[AUDIENCES.index(level) :]


def wider(level, than):
    """Whether `level` reaches further than `than`."""
    return AUDIENCES.index(level) > AUDIENCES.index(than)


def clamp(level):
    """`level` if it is accepted, else the widest accepted level below it (`me` for an unknown one)."""
    if level in ACCEPTED:
        return level
    if level in AUDIENCES:
        return [a for a in ACCEPTED if AUDIENCES.index(a) < AUDIENCES.index(level)][-1]
    return ACCEPTED[0]


CHOICES = [(a, a) for a in AUDIENCES]
