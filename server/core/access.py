"""Who may see what. Every endpoint that returns team or archer data goes through here."""

from django.conf import settings
from django.utils.translation import gettext
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from push import notify

from . import clubs

from .audience import ACCEPTED, AUDIENCES, MINOR_MAX, at_least, clamp, wider  # noqa: F401  (the order lives in audience.py)
from .friends import is_minor
from .models import COACH_ROLES, Invite, Role, Team, TeamMember, User, normalize_code


class InviteError(Exception):
    pass


def teams_of(user):
    return Team.objects.filter(memberships__user=user)


def role_in(user, team):
    return TeamMember.objects.filter(team=team, user=user).values_list("role", flat=True).first()


def is_coach_in(user, team):
    return role_in(user, team) in COACH_ROLES


def is_admin_in(user, team):
    return role_in(user, team) == Role.ADMIN


def can_create_teams(user):
    """Everybody, unless the server limits it (settings.TEAM_CREATION_OPEN); then superusers and the accounts allowed in the admin."""
    return settings.TEAM_CREATION_OPEN or user.is_superuser or user.can_create_teams


def team_full_message(team):
    """Why nobody else can join `team`, or None while it has room (settings.MAX_TEAM_MEMBERS, 0 is no limit)."""
    cap = settings.MAX_TEAM_MEMBERS
    if cap and TeamMember.objects.filter(team=team).count() >= cap:
        return gettext("This team has reached the limit of %(n)s members on this server.") % {"n": cap}
    return None


def accounts_full_message():
    """Why no new account can be made, or None (settings.MAX_ACCOUNTS counts accounts that can sign in, 0 is no limit)."""
    cap = settings.MAX_ACCOUNTS
    if cap and User.objects.filter(is_managed=False, is_active=True).count() >= cap:
        return gettext("This server takes no new accounts at the moment.")
    return None


def members_visible_to(user, team):
    """Coaches and admins see everyone in the team; archers see the staff and themselves."""
    members = TeamMember.objects.filter(team=team).select_related("user__profile")
    if is_coach_in(user, team):
        return members
    return members.filter(Q(role__in=COACH_ROLES) | Q(user=user))


def archers_visible_to(user):
    """Users whose training data `user` may read: themselves, the archers in teams they coach, and the
    coaches of those teams who have turned on `also_shoots`."""
    coached = TeamMember.objects.filter(user=user, role__in=COACH_ROLES).values("team")
    shooters = (
        TeamMember.objects.filter(team__in=coached)
        .filter(Q(role=Role.ARCHER) | Q(role__in=COACH_ROLES, also_shoots=True))
        .values("user")
    )
    return User.objects.filter(Q(pk=user.pk) | Q(pk__in=shooters))


def teammates_of(user):
    """Users who share a team with `user` (any role), without `user`: who a session at level `team` reaches."""
    teams = TeamMember.objects.filter(user=user).values("team")
    return TeamMember.objects.filter(team__in=teams).exclude(user=user).values("user")


def shut_out(viewer):
    """Users hidden from `viewer` by a block either way, unless they share a team: the team rules win
    (specs/design/blocking.md). A queryset of users, for filters in queries."""
    from .friends import blocked_either_way

    return blocked_either_way(viewer).exclude(pk__in=teammates_of(viewer))


def can_view(viewer, owner, visibility):
    """Whether `viewer` may see training data of `owner` that has this `visibility`: the owner always; a coach of the
    owner when the level reaches coaches. Rows of a model go through its `visible_to`, which says the same in a query."""
    if viewer.pk == owner.pk:
        return True
    return visibility in at_least("coaches") and archers_visible_to(viewer).filter(pk=owner.pk).exists()


def note_teams(coach, archer):
    """Teams in which `coach` may write notes about `archer`: teams they coach where the person is an
    archer, or a coach who shares their training."""
    coached = TeamMember.objects.filter(user=coach, role__in=COACH_ROLES).values("team")
    shooting = (
        TeamMember.objects.filter(user=archer)
        .filter(Q(role=Role.ARCHER) | Q(role__in=COACH_ROLES, also_shoots=True))
        .values("team")
    )
    return Team.objects.filter(pk__in=coached).filter(pk__in=shooting).order_by("name")


def can_plan(user, team):
    """Who edits the schedule of a team: its coaches and admins. Every member reads it (`teams_of`)."""
    return is_coach_in(user, team)


def can_tag(user, team, archer):
    """Whether `user` may link a row about `archer` (a session, note or photo) to an event of `team`: the coach of the team
    for an archer of that team, or anyone in the team for their own rows (a link is a label, not visibility)."""
    if user.pk == archer.pk:
        return teams_of(user).filter(pk=team.pk).exists()
    return note_teams(user, archer).filter(pk=team.pk).exists()


@transaction.atomic
def redeem_invite(code, user):
    """Add `user` to the invite's team. The same error for every failure, so codes can't be probed."""
    invite = Invite.objects.select_for_update().filter(code=normalize_code(code)).first()
    if invite is None or not invite.is_usable:
        raise InviteError(gettext("Invalid or expired invite code"))
    if TeamMember.objects.filter(team=invite.team, user=user).exists():
        raise InviteError(gettext("You are already a member of this team"))
    if full := team_full_message(invite.team):
        raise InviteError(full)
    TeamMember.objects.create(team=invite.team, user=user, role=invite.role)
    clubs.joined(invite.team, user, invite.role)
    invite.used_by = user
    invite.used_at = timezone.now()
    invite.save(update_fields=["used_by", "used_at"])
    notify.code_used(invite.created_by_id, invite.team, user)
    return invite.team


def relation_to(viewer, person):
    """How `viewer` stands to `person`, the closest of: `me` (the same user), `coaches` (the viewer is coach or admin in a
    team the person is in), `team` (they share a team), `friends` (accepted friends), or None. See `relations_of` for
    many people at once."""
    from .friends import pair

    if viewer.pk == person.pk:
        return "me"
    roles = list(TeamMember.objects.filter(user=viewer, team__in=TeamMember.objects.filter(user=person).values("team")).values_list("role", flat=True))
    if roles:
        return "coaches" if any(r in COACH_ROLES for r in roles) else "team"
    friendship = pair(viewer, person)
    return "friends" if friendship and friendship.accepted_at else None


def relations_of(viewer):
    """`relation_to` for everybody who shares a team with `viewer` or is their friend, in two queries: {user id: relation}."""
    from .friends import friend_ids

    mine = dict(TeamMember.objects.filter(user=viewer).values_list("team_id", "role"))
    relations = {viewer.pk: "me"}
    for user_id, team_id in TeamMember.objects.filter(team__in=mine).exclude(user=viewer).values_list("user_id", "team_id"):
        if mine[team_id] in COACH_ROLES:
            relations[user_id] = "coaches"
        else:
            relations.setdefault(user_id, "team")
    for user_id in friend_ids(viewer):
        relations.setdefault(user_id, "friends")
    return relations


def sees_person(relation, profile, managed=False):
    """Whether a viewer in `relation` to a person sees their name and picture: the person's `visibility` must reach that
    far (`team` reaches the team and the coaches, `coaches` only the coaches, `me` only themselves, `everyone` every
    account, `relation` None included). A friend always does: asking and accepting showed the name (specs/design/friends.md).
    A profile without an account has no say: only its coaches see it."""
    if managed:
        return relation == "coaches"
    if relation == "friends":
        return True
    if relation is None:
        return profile.visibility == "everyone"
    return profile.visibility in at_least(relation)


def openable_person(viewer, user_id):
    """The person whose profile page `viewer` may open, with the relation, or (None, None): whoever the viewer sees by
    name (`sees_person`), so friends always, anyone whose profile is `everyone`, and profiles without an account only
    for their coaches. Inactive accounts never, minors never for strangers, and nobody behind a block outside a shared
    team (`shut_out`). The same answer for an id that does not exist."""
    # A profile without an account is never active (nobody signs in as it), yet its coaches open it.
    person = User.objects.filter(Q(is_active=True) | Q(is_managed=True), pk=user_id).select_related("profile").first()
    if person is None:
        return None, None
    relation = relation_to(viewer, person)
    if not sees_person(relation, person.profile, person.is_managed):
        return None, None
    if relation is None and is_minor(person):  # a minor's `everyone` from before a corrected birth date
        return None, None
    if relation is None and shut_out(viewer).filter(pk=person.pk).exists():  # a block ended any friendship
        return None, None
    return person, relation


def equipment_owners_for(viewer):
    """Users whose equipment `viewer` may read: the archers they coach (and themselves), and others by the owner's
    `equipment_visibility` (specs/design/one-profile.md): teammates from `team` up, friends from `friends` up, anyone
    from `everyone` up when the owner shows their name to everyone and is not a minor (a stranger cannot open the
    profile otherwise). Profiles without an account have no say: only their coaches."""
    from .friends import adult_born_before, friends_of

    others = User.objects.filter(is_managed=False, is_active=True)
    team = Q(pk__in=teammates_of(viewer), profile__equipment_visibility__in=at_least("team"))
    friends = Q(pk__in=friends_of(viewer), profile__equipment_visibility__in=at_least("friends"))
    everyone = (
        Q(profile__equipment_visibility="everyone", profile__visibility="everyone")
        & ~Q(profile__date_of_birth__gt=adult_born_before())
        & ~Q(pk__in=shut_out(viewer).values("pk"))
    )
    return User.objects.filter(Q(pk__in=archers_visible_to(viewer)) | Q(pk__in=others.filter(team | friends | everyone).values("pk")))


def can_see_equipment(viewer, owner):
    return equipment_owners_for(viewer).filter(pk=owner.pk).exists()


def can_see_avatar(viewer, person):
    """The picture follows the person's `visibility` (`sees_person`). Hidden for an archer under 18 without consent on
    record. MemberSerializer and the roster apply the same rule through `relations_of`: keep them together."""
    profile = person.profile
    if not profile.avatar or not profile.avatar_allowed:
        return False
    return sees_person(relation_to(viewer, person), profile, person.is_managed)


def check_visibility(value, writer, owner):
    """For a serializer that takes `visibility`: only the owner chooses, and only levels that are built. Returns `value`."""
    from rest_framework import serializers

    if writer.pk != owner.pk:
        raise serializers.ValidationError(gettext("Only the archer can choose who sees this"))
    if value not in ACCEPTED:
        raise serializers.ValidationError(gettext("Not available yet"))
    if wider(value, MINOR_MAX) and is_minor(owner):
        raise serializers.ValidationError(gettext("Archers under 18 can share with their friends at most"))
    return value


def starting_visibility(owner, created_by):
    """What a new session starts with: the archer's own default; `coaches` when someone else created it (a coach
    who opened it for the archer must see it, and a profile without an account has no say)."""
    return owner.profile.training_visibility if created_by.pk == owner.pk else "coaches"
