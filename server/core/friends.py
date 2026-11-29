"""Friends and finding people by name. See specs/design/friends.md.

A friendship needs a request and its acceptance. Friends see each other's name and picture whatever the profile level,
and sessions shared at level `friends`. Archers under 18 are never found by strangers and make friends only with people
who share a team with them.
"""

from datetime import date

from django.db.models import Q
from django.utils import timezone

from .models import Block, Friendship, User

SEARCH_MIN = 2  # characters before a search runs
SEARCH_LIMIT = 20


def adult_born_before(today=None):
    """Someone born on or before this day is 18 or older."""
    today = today or timezone.localdate()
    try:
        return today.replace(year=today.year - 18)
    except ValueError:  # 29 February
        return date(today.year - 18, 2, 28)


def is_minor(user):
    """Under 18 by the date of birth. Unknown age counts as adult, as for video (`Profile.video_allowed`)."""
    age = user.profile.age
    return age is not None and age < 18


def friend_ids(user):
    """Ids of the accepted friends of `user`."""
    rows = Friendship.objects.filter(Q(from_user=user) | Q(to_user=user), accepted_at__isnull=False).values_list("from_user_id", "to_user_id")
    return {b if a == user.pk else a for a, b in rows}


def friends_of(user):
    """The accepted friends of `user`, as a queryset of users (for filters in queries)."""
    sent = Friendship.objects.filter(from_user=user, accepted_at__isnull=False).values("to_user")
    received = Friendship.objects.filter(to_user=user, accepted_at__isnull=False).values("from_user")
    return User.objects.filter(Q(pk__in=sent) | Q(pk__in=received))


def blocked_either_way(user):
    """Users `user` blocked or who blocked `user`, as a queryset of users, teammates included (specs/design/blocking.md).
    `access.shut_out` is the same without teammates: what hides people and their rows."""
    made = Block.objects.filter(blocker=user).values("blocked")
    received = Block.objects.filter(blocked=user).values("blocker")
    return User.objects.filter(Q(pk__in=made) | Q(pk__in=received))


def pair(a, b):
    """The friendship or request between `a` and `b`, whoever asked, or None."""
    return Friendship.objects.filter(Q(from_user=a, to_user=b) | Q(from_user=b, to_user=a)).first()


def findable_by(viewer):
    """The people `viewer` may find and ask: accounts other than the viewer whose name the viewer sees already (a
    teammate the roster shows, a friend), and adults who show their name to everyone. A minor viewer finds only the
    first kind, so a minor's friends come from their teams. Never someone blocked either way, a teammate included."""
    from .access import relations_of, sees_person

    relations = relations_of(viewer)
    known = User.objects.filter(pk__in=[pk for pk in relations if pk != viewer.pk], is_active=True, is_managed=False).select_related("profile")
    shown = [u.pk for u in known if sees_person(relations[u.pk], u.profile)]
    people = User.objects.filter(is_active=True, is_managed=False).exclude(pk=viewer.pk).exclude(pk__in=blocked_either_way(viewer).values("pk"))
    if is_minor(viewer):
        return people.filter(pk__in=shown)
    strangers = Q(profile__visibility="everyone") & ~Q(profile__date_of_birth__gt=adult_born_before())
    return people.filter(strangers | Q(pk__in=shown))


def may_ask(viewer, person):
    """Whether `viewer` may send `person` a request: the search would find them."""
    return findable_by(viewer).filter(pk=person.pk).exists()


def search(viewer, query):
    """People `viewer` may find whose name contains `query`, by name. Empty below `SEARCH_MIN` characters."""
    query = query.strip()
    if len(query) < SEARCH_MIN:
        return User.objects.none()
    return findable_by(viewer).filter(profile__name__icontains=query).select_related("profile").order_by("profile__name", "pk")[:SEARCH_LIMIT]


def state_of(viewer, people):
    """{user id: (state, request id)} for `people`: `friend`, `sent`, `received`, or no entry."""
    ids = [p.pk for p in people]
    rows = Friendship.objects.filter(Q(from_user=viewer, to_user__in=ids) | Q(to_user=viewer, from_user__in=ids))
    out = {}
    for f in rows:
        other = f.to_user_id if f.from_user_id == viewer.pk else f.from_user_id
        if f.accepted_at:
            out[other] = ("friend", f.pk)
        else:
            out[other] = ("sent" if f.from_user_id == viewer.pk else "received", f.pk)
    return out
