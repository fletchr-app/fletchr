"""Archers without an account: a coach keeps a profile for them, and the archer takes it over later."""

from django.utils.translation import gettext
from django.db import transaction

from django.utils import timezone

from push import notify

from .models import COACH_ROLES, ClaimCode, Role, Team, TeamMember, Tombstone, User, normalize_code


class ClaimError(Exception):
    pass


def find_claim(code):
    return ClaimCode.objects.select_related("profile__profile", "team").filter(code=normalize_code(code)).first()


def managed_archer(coach, team, user_id):
    """The managed profile `user_id` in `team`, if `coach` coaches that team."""
    if not TeamMember.objects.filter(team=team, user=coach, role__in=COACH_ROLES).exists():
        return None
    return User.objects.filter(pk=user_id, is_managed=True, memberships__team=team).first()


def can_write_sessions_of(user, owner):
    """Sessions are written by their owner, or by a coach of a managed profile's team."""
    if owner.pk == user.pk:
        return True
    if not owner.is_managed:
        return False
    coached = TeamMember.objects.filter(user=user, role__in=COACH_ROLES).values("team")
    return TeamMember.objects.filter(user=owner, team__in=coached).exists()


# What a coach may have entered on a profile without an account (ManagedArcherSerializer), taken over where the account has nothing.
CLAIMED_FIELDS = ["dominant_hand", "dominant_eye", "date_of_birth", "bow_types", "gender", "draw_length"]


def _take_details(profile, user):
    """The details the coaches kept go into the account's empty fields; what the account has stays. Memberships
    (association and club) the account does not have yet are added after its own."""
    src, dst = profile.profile, user.profile
    taken = [name for name in CLAIMED_FIELDS if getattr(src, name) not in (None, "", []) and getattr(dst, name) in (None, "", [])]
    for name in taken:
        setattr(dst, name, getattr(src, name))
    if taken:
        dst.save(update_fields=taken)
    have = set(user.affiliations.values_list("association", "club_id"))
    rows = [a for a in profile.affiliations.all() if (a.association, a.club_id) not in have]
    start = user.affiliations.count()
    for i, row in enumerate(rows):
        row.user, row.position = user, start + i
        row.save(update_fields=["user", "position"])
    # Classes the coaches set for a season, unless the account has one for that table and season; the rest goes with the profile.
    have = set(user.class_overrides.values_list("table", "season"))
    for override in profile.class_overrides.all():
        if (override.table, override.season) not in have:
            override.user = user
            override.save(update_fields=["user"])


@transaction.atomic
def claim_profile(code, user):
    """
    Move everything of the managed profile (team membership, sessions, coach notes) to `user`, then remove
    the profile. The same error for every failure, so codes cannot be probed. Refused for a coach of the
    profile's team: they would not be an archer there, and the coaches would lose sight of the sessions.
    """
    from media.models import Media
    from notes.models import Note
    from training.models import SessionTombstone, TrainingSession

    claim = ClaimCode.objects.select_for_update().select_related("profile").filter(code=normalize_code(code)).first()
    if claim is None or not claim.is_usable:
        raise ClaimError(gettext("Invalid or expired code"))
    profile = claim.profile
    if user.is_managed or profile.pk == user.pk:
        raise ClaimError(gettext("Invalid or expired code"))
    memberships = list(TeamMember.objects.filter(user=profile))
    for m in memberships:
        mine = TeamMember.objects.filter(team=m.team, user=user).first()
        if mine is not None and mine.role != Role.ARCHER:
            raise ClaimError(gettext("You are a coach in this team. A profile of an archer can only be taken over by an archer."))
    for m in memberships:
        if TeamMember.objects.filter(team=m.team, user=user).exists():
            m.delete()  # already in the team: keep your own membership
        else:
            m.user = user
            m.save(update_fields=["user"])
    TrainingSession.objects.filter(owner=profile).update(owner=user)
    SessionTombstone.objects.filter(owner=profile).update(owner=user)
    Tombstone.objects.filter(owner=profile).update(owner=user)
    Media.objects.filter(owner=profile).update(owner=user, updated_at=timezone.now())  # the files keep their names, which hold the old id
    Note.objects.filter(archer=profile).update(archer=user, updated_at=timezone.now())
    _take_details(profile, user)
    team = claim.team
    if profile.profile.avatar and not user.profile.avatar:
        # The coach's picture becomes the archer's (the file keeps its name); without this the delete below would remove it.
        user.profile.avatar, user.profile.avatar_updated_at = profile.profile.avatar.name, profile.profile.avatar_updated_at
        user.profile.save(update_fields=["avatar", "avatar_updated_at"])
        profile.profile.avatar = ""
        profile.profile.save(update_fields=["avatar"])
    profile.delete()  # its claim codes go with it
    notify.code_used(claim.created_by_id, team, user)
    return team


def delete_team(team):
    """Delete the team with what belongs to it, among it the profiles of archers without an account (only those of this team)."""
    profiles = User.objects.filter(is_managed=True, memberships__team=team)
    profiles.exclude(memberships__team__in=Team.objects.exclude(pk=team.pk)).delete()
    team.delete()


def redeem_code(code, user):
    """What registration does with the code a person typed: a claim code takes over a profile, an invite adds to a team.
    Raises ValidationError({"invite_code": ...}); the caller rolls back the new user."""
    from rest_framework.exceptions import ValidationError

    from . import access

    try:
        if find_claim(code) is not None:
            return claim_profile(code, user)
        return access.redeem_invite(code, user)
    except (access.InviteError, ClaimError) as e:
        raise ValidationError({"invite_code": str(e)})
