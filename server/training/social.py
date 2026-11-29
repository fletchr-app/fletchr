"""Thumbs up and comments on sessions. See specs/design/thumbs-comments.md.

Whoever can see a session (the owner, the owner's coaches, teammates when it is shared with the team) may read, give a
thumbs up and comment. They follow the session: when its visibility is taken back, those who no longer see it no
longer see them either.
"""
from django.db.models import Count, OuterRef, Q, Subquery
from django.utils.translation import gettext

from core.access import relations_of, sees_person, shut_out
from core.models import COACH_ROLES, TeamMember, display_name

from .models import Comment, Thumb, TrainingSession

LATEST_CHARS = 140  # what a card shows of the latest comment; the app cuts it to one line


def reactable_sessions(viewer):
    """The sessions `viewer` may give a thumbs up on and comment: the coach read (`visible_to`) and the read of teammates
    and friends (`shared_with`). Not a stranger's read of a public session: strangers only read (specs/design/person-profile.md)."""
    sessions = TrainingSession.objects
    return sessions.filter(Q(pk__in=sessions.visible_to(viewer).values("pk")) | Q(pk__in=sessions.shared_with(viewer).values("pk")))


def readable_sessions(viewer):
    """The sessions `viewer` may see at all, thumbs and comments included: `reactable_sessions` and public sessions."""
    sessions = TrainingSession.objects
    return sessions.filter(Q(pk__in=reactable_sessions(viewer).values("pk")) | Q(pk__in=sessions.public_for(viewer).values("pk")))


def thumbs_for(viewer):
    """Thumbs `viewer` sees: not those of people behind a block (`shut_out`, specs/design/blocking.md)."""
    return Thumb.objects.exclude(user__in=shut_out(viewer))


def comments_for(viewer):
    """Comments `viewer` sees: not those of people behind a block."""
    return Comment.objects.exclude(author__in=shut_out(viewer))


def shows_name(viewer, author, relations):
    """Whether `viewer` sees the author's name, as in the roster (`relations` from `relations_of(viewer)`)."""
    return author.pk == viewer.pk or sees_person(relations.get(author.pk), author.profile, author.is_managed)


def author_name(viewer, author, relations):
    """The author's name as the roster would show it to `viewer`; someone who hides it shows as a team member."""
    return display_name(author) if shows_name(viewer, author, relations) else gettext("Team member")


def can_delete(viewer, comment, session):
    """The author, the session's owner, and the coaches and admins of a team the owner is in."""
    if viewer.pk in (comment.author_id, session.owner_id):
        return True
    return TeamMember.objects.filter(
        user=viewer, role__in=COACH_ROLES, team__in=TeamMember.objects.filter(user_id=session.owner_id).values("team")
    ).exists()


def social_for(viewer, session_ids):
    """{session id: {thumbs, mine, comments, latest}} for the given sessions, in a fixed number of queries. Sessions
    without any thumb or comment are in it too, with zeros. The caller checks that `viewer` may see them."""
    ids = list(session_ids)
    if not ids:
        return {}
    thumbs = dict(thumbs_for(viewer).filter(session__in=ids).values("session").annotate(n=Count("id")).values_list("session", "n"))
    mine = set(Thumb.objects.filter(session__in=ids, user=viewer).values_list("session", flat=True))
    shown = comments_for(viewer)
    newest = shown.filter(session=OuterRef("pk")).order_by("-created_at", "-id").values("pk")[:1]
    hidden = Q(comments__author__in=shut_out(viewer))
    rows = TrainingSession.objects.filter(pk__in=ids).annotate(n=Count("comments", filter=~hidden), latest=Subquery(newest)).values_list("pk", "n", "latest")
    latest_ids = [latest for _, _, latest in rows if latest]
    latest = {c.pk: c for c in Comment.objects.filter(pk__in=latest_ids).select_related("author__profile")}
    relations = relations_of(viewer) if latest else {}
    out = {}
    for pk, n, latest_id in rows:
        c = latest.get(latest_id)
        out[pk] = {
            "thumbs": thumbs.get(pk, 0),
            "mine": pk in mine,
            "comments": n,
            "latest": {"author_name": author_name(viewer, c.author, relations), "text": c.text[:LATEST_CHARS]} if c else None,
        }
    return out


def active_own_sessions(viewer):
    """The viewer's own sessions that have at least one thumb or comment: what `/api/me/social/` reports."""
    own = TrainingSession.objects.filter(owner=viewer)
    return own.filter(Q(pk__in=Thumb.objects.filter(session__owner=viewer).values("session")) | Q(pk__in=Comment.objects.filter(session__owner=viewer).values("session")))
