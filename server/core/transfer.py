"""Move everything of one account to another (a person changed how they sign in, ADR 0005).

The list of what points at a user is not written here, it is discovered (`relations()`): every relation to `User` must have
an entry in `HANDLERS`, and `core/tests/test_transfer_guard.py` fails when a new one has none. When you add a model that
points at a user, add its field to `HANDLERS` in the same change.
"""

from dataclasses import dataclass, field

from django.apps import apps
from django.core.files.base import ContentFile
from django.db import models, transaction
from django.utils.translation import gettext
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .models import Profile, TeamMember, User


class TransferError(Exception):
    pass


MOVE = "move"  # repoint the rows: Model.objects.filter(field=source).update(field=target)
SPECIAL = "special"  # done by hand below (unique rows, the profile)
IGNORE = "ignore"  # stays where it is, the reason is the value

HANDLERS: dict[str, object] = {
    "core.Profile.user": SPECIAL,
    "core.Affiliation.user": SPECIAL,  # the source's list replaces the target's, like the profile fields: see _affiliations
    "core.ClassOverride.user": SPECIAL,  # one per table and season, the source's wins: see _class_overrides
    "core.ClassOverride.set_by": MOVE,
    "core.Club.created_by": MOVE,  # an unconfirmed club stays findable for the person who made it
    "core.TeamMember.user": SPECIAL,
    "core.Profile.video_consent_by": MOVE,
    "core.Invite.created_by": MOVE,
    "core.Invite.used_by": MOVE,
    "core.ClaimCode.profile": MOVE,
    "core.ClaimCode.created_by": MOVE,
    "equipment.Bow.owner": MOVE,
    "equipment.ArrowSet.owner": MOVE,
    "equipment.Setup.owner": MOVE,
    "training.TrainingSession.owner": MOVE,
    "training.TrainingSession.opened_by": MOVE,
    "training.SessionTombstone.owner": MOVE,
    "core.Tombstone.owner": MOVE,
    "notes.Note.author": MOVE,
    "notes.Note.archer": MOVE,
    "evaluations.TemplateVersion.created_by": MOVE,
    "evaluations.Evaluation.archer": MOVE,
    "evaluations.Evaluation.author": MOVE,
    "checklists.ChecklistTemplate.created_by": MOVE,
    "checklists.Checklist.archer": MOVE,
    "checklists.Checklist.assigned_by": MOVE,
    "checklists.ChecklistEntry.ticked_by": MOVE,
    "checklists.ChecklistNote.updated_by": MOVE,
    "checklists.ChecklistDocument.uploaded_by": MOVE,
    "homework.Homework.archer": MOVE,
    "homework.Homework.created_by": MOVE,
    "homework.HomeworkTick.ticked_by": MOVE,
    "badges.Badge.created_by": MOVE,
    "badges.BadgeAward.archer": SPECIAL,  # one per badge and archer: see _badges
    "badges.BadgeAward.awarded_by": MOVE,
    "achievements.Achievement.user": SPECIAL,  # worked out again from the sessions: see _achievements
    "media.Media.owner": MOVE,
    "media.Media.uploaded_by": MOVE,
    "training.Comment.author": MOVE,
    "training.Thumb.user": SPECIAL,  # one per person and session: see _thumbs
    "core.Friendship.from_user": SPECIAL,  # one per pair: see _friendships
    "core.Friendship.to_user": SPECIAL,
    "core.Block.blocker": SPECIAL,  # one per direction: see _blocks
    "core.Block.blocked": SPECIAL,
    "push.RequestNotice.asker": (IGNORE, "only stops a second push within a day; the source is deactivated"),
    "push.RequestNotice.asked": (IGNORE, "only stops a second push within a day; the source is deactivated"),
    "push.Device.user": (IGNORE, "the source is deactivated and sends skip inactive users; the target registers its own phones"),
    "core.SocialIdentity.user": (IGNORE, "stays with the old account: its Google ID then points at a deactivated user and cannot sign in"),
    "core.PasswordReset.user": (IGNORE, "dead after the move"),
    "core.EmailChange.user": (IGNORE, "dead after the move: a pending address of the old account"),
    "token_blacklist.OutstandingToken.user": (IGNORE, "the tokens are blacklisted"),
    "admin.LogEntry.user": (IGNORE, "history of the admin site"),
    "core.User.groups": (IGNORE, "set by the admin; staff cannot be transferred"),
    "core.User.user_permissions": (IGNORE, "set by the admin; staff cannot be transferred"),
    "core.User_groups.user": (IGNORE, "the same as core.User.groups"),
    "core.User_user_permissions.user": (IGNORE, "the same as core.User.user_permissions"),
}

# Profile fields: copied from the source (the source wins), or left alone. A field in neither list fails the guard test.
COPY_FIELDS = ["name", "dominant_hand", "dominant_eye", "date_of_birth", "bow_types", "gender", "draw_length", "units", "training_visibility", "training_visibility_chosen", "visibility", "equipment_visibility", "equipment_visibility_chosen", "push_notes", "push_evaluations", "push_team", "push_thumbs", "push_comments", "push_friends", "push_badges", "push_homework", "video_consent_at", "video_consent_by"]
SKIP_FIELDS = ["id", "user", "avatar", "avatar_updated_at", "media_quota_mb"]  # an admin sets the quota of the account, it does not move with the data; the avatar is a file: see FILE_FIELDS

# Every FileField of the project and what happens to its file.
FILE_FIELDS = {
    "core.Profile.avatar": "copied to the target under a new name, the source file is deleted after the commit",
    "media.Media.file": "stays where it is (its name holds the old id, which does not matter for serving)",
    "media.Media.thumbnail": "stays where it is",
    "checklists.ChecklistDocument.file": "stays where it is (its name holds the team and the document, not a user)",
}


def relations():
    """(key, relation) for every relation that involves `User`, hidden ones and the tables of many-to-many fields included."""
    for f in User._meta.get_fields(include_hidden=True):
        if not f.is_relation:
            continue
        if f.auto_created and not f.concrete:  # a relation from another model to User
            yield f"{f.related_model._meta.label}.{f.field.name}", f
        else:  # a many-to-many field of User itself
            yield f"{f.model._meta.label}.{f.name}", f


def models_with_files():
    for model in apps.get_models():
        for f in model._meta.get_fields():
            if isinstance(f, models.FileField):
                yield f"{model._meta.label}.{f.name}"


def _handler(key):
    value = HANDLERS[key]
    return (value, None) if isinstance(value, str) else value


@dataclass
class Report:
    moved: dict[str, int] = field(default_factory=dict)
    memberships_moved: int = 0
    memberships_merged: int = 0
    avatar: bool = False
    dry_run: bool = False

    @property
    def total(self):
        return sum(self.moved.values()) + self.memberships_moved


def _data_of(user):
    """Rows of the user's own recordings; a fresh account made through an invite has none."""
    from badges.models import BadgeAward
    from checklists.models import Checklist
    from equipment.models import ArrowSet, Bow, Setup
    from evaluations.models import Evaluation
    from homework.models import Homework
    from media.models import Media
    from notes.models import Note
    from training.models import TrainingSession

    return {
        "sessions": TrainingSession.objects.filter(owner=user).count(),
        "bows": Bow.objects.filter(owner=user).count(),
        "arrow sets": ArrowSet.objects.filter(owner=user).count(),
        "setups": Setup.objects.filter(owner=user).count(),
        "photos and videos": Media.objects.filter(owner=user).count(),
        "notes about them": Note.objects.filter(archer=user).count(),
        "evaluations about them": Evaluation.objects.filter(archer=user).count(),
        "checklists": Checklist.objects.filter(archer=user).count(),
        "homework": Homework.objects.filter(archer=user).count(),
        "badges": BadgeAward.objects.filter(archer=user).count(),
    }


def check(source, target):
    if source.pk == target.pk:
        raise TransferError(gettext("Source and target are the same account"))
    for user in (source, target):
        if user.is_managed or user.is_superuser or user.is_staff:
            raise TransferError(gettext("%(email)s is a profile without an account or an admin of the site") % {"email": user.email})
    if not target.is_active:
        raise TransferError(gettext("%(email)s is deactivated") % {"email": target.email})
    has = {k: n for k, n in _data_of(target).items() if n}
    if has:
        raise TransferError(
            gettext("%(email)s already has data (%(what)s). Only an account without data can receive one.")
            % {"email": target.email, "what": ", ".join(f"{n} {k}" for k, n in has.items())}
        )


def _memberships(source, target, report):
    for m in TeamMember.objects.filter(user=source).select_related("team"):
        mine = TeamMember.objects.filter(team=m.team, user=target).first()
        if mine is None:
            m.user = target
            m.save(update_fields=["user"])
            report.memberships_moved += 1
        elif mine.role == m.role:
            mine.also_shoots = mine.also_shoots or m.also_shoots
            mine.save(update_fields=["also_shoots"])
            m.delete()  # in the team already: keep the target's row
            report.memberships_merged += 1
        else:
            raise TransferError(
                gettext("Both are in %(team)s with different roles (%(a)s and %(b)s). Change one of them first.")
                % {"team": m.team.name, "a": m.role, "b": mine.role}
            )


def _profile(source, target, report, dry_run):
    src, dst = source.profile, target.profile
    for name in COPY_FIELDS:
        value = getattr(src, name)
        if name == "name" and not value:
            continue  # the target keeps its own name when the source has none
        setattr(dst, name, value)
    old_target_file = None
    if src.avatar:
        report.avatar = True
        if not dry_run:
            old_target_file = dst.avatar.name or None
            with src.avatar.open("rb") as handle:
                dst.avatar.save("avatar.jpg", ContentFile(handle.read()), save=False)
            dst.avatar_updated_at = src.avatar_updated_at
            gone = src.avatar.name
            src.avatar = ""
            src.avatar_updated_at = None
            storage = Profile._meta.get_field("avatar").storage
            for name in filter(None, [gone, old_target_file]):
                transaction.on_commit(lambda name=name: storage.delete(name))
    dst.save()
    for name in COPY_FIELDS:
        if name != "video_consent_by":
            setattr(src, name, Profile._meta.get_field(name).get_default() if name != "name" else "")
    src.video_consent_by = None
    src.save()


def _thumbs(source, target, report):
    """A thumbs up the target already gave the same session is kept once; the others move."""
    from training.models import Thumb

    Thumb.objects.filter(user=source, session__in=Thumb.objects.filter(user=target).values("session")).delete()
    count = Thumb.objects.filter(user=source).update(user=target)
    if count:
        report.moved["training.Thumb.user"] = count


def _affiliations(source, target, report):
    """The source's memberships of associations replace the target's (the source wins, as for the profile fields), if it has any."""
    from .models import Affiliation

    if Affiliation.objects.filter(user=source).exists():
        Affiliation.objects.filter(user=target).delete()
        report.moved["core.Affiliation.user"] = Affiliation.objects.filter(user=source).update(user=target)


def _class_overrides(source, target, report):
    """The source's classes for a season replace the target's of the same table and season (the source wins, as for the details)."""
    from .models import ClassOverride

    mine = ClassOverride.objects.filter(user=source)
    for table, season in mine.values_list("table", "season"):
        ClassOverride.objects.filter(user=target, table=table, season=season).delete()
    count = mine.update(user=target)
    if count:
        report.moved["core.ClassOverride.user"] = count


def _badges(source, target, report):
    """A badge the target has already is kept once (the target's award); the others move."""
    from badges.models import BadgeAward

    BadgeAward.objects.filter(archer=source, badge__in=BadgeAward.objects.filter(archer=target).values("badge")).delete()
    count = BadgeAward.objects.filter(archer=source).update(archer=target)
    if count:
        report.moved["badges.BadgeAward.archer"] = count


def _achievements(source, target, report):
    """Achievements follow the sessions: the source's go, and the target's are worked out again once the sessions have
    moved (dated by the sessions that reach them, so nothing changes for a target without sessions of its own)."""
    from achievements.models import Achievement
    from achievements.rules import award

    Achievement.objects.filter(user=source).delete()
    count = len(award(target.pk))
    if count:
        report.moved["achievements.Achievement.user"] = count


def _friendships(source, target, report):
    """A friendship between the two accounts goes; one with a person the target has a friendship or request with
    already is kept once (the target's, accepted if either was); the others move."""
    from django.db.models import Q

    from .models import Friendship

    Friendship.objects.filter(Q(from_user=source, to_user=target) | Q(from_user=target, to_user=source)).delete()
    count = 0
    for f in Friendship.objects.filter(Q(from_user=source) | Q(to_user=source)):
        other = f.to_user_id if f.from_user_id == source.pk else f.from_user_id
        mine = Friendship.objects.filter(Q(from_user=target, to_user_id=other) | Q(from_user_id=other, to_user=target)).first()
        if mine:
            if f.accepted_at and not mine.accepted_at:
                mine.accepted_at = f.accepted_at
                mine.save(update_fields=["accepted_at"])
            f.delete()
            continue
        if f.from_user_id == source.pk:
            f.from_user = target
        else:
            f.to_user = target
        f.save(update_fields=["from_user", "to_user"])
        count += 1
    if count:
        report.moved["core.Friendship"] = count


def _blocks(source, target, report):
    """Blocks made by or against the source move to the target, once; a block between the two accounts goes."""
    from django.db.models import Q

    from .models import Block

    Block.objects.filter(Q(blocker=source, blocked=target) | Q(blocker=target, blocked=source)).delete()
    Block.objects.filter(blocker=source, blocked__in=Block.objects.filter(blocker=target).values("blocked")).delete()
    Block.objects.filter(blocked=source, blocker__in=Block.objects.filter(blocked=target).values("blocker")).delete()
    count = Block.objects.filter(blocker=source).update(blocker=target) + Block.objects.filter(blocked=source).update(blocked=target)
    if count:
        report.moved["core.Block"] = count


def transfer_account(source, target, *, dry_run=False) -> Report:
    """Move the data of `source` to `target`, deactivate `source`. All or nothing; `dry_run` does everything and rolls back, so the counts are real."""
    report = Report(dry_run=dry_run)
    with transaction.atomic():
        source = User.objects.select_for_update().get(pk=source.pk)
        target = User.objects.select_for_update().get(pk=target.pk)
        check(source, target)
        _memberships(source, target, report)
        _profile(source, target, report, dry_run)
        _affiliations(source, target, report)
        _class_overrides(source, target, report)
        _thumbs(source, target, report)
        _badges(source, target, report)
        _friendships(source, target, report)
        _blocks(source, target, report)
        for key, relation in relations():
            handler, _ = _handler(key)
            if handler != MOVE:
                continue
            model, name = relation.related_model, relation.field.name
            count = model.objects.filter(**{name: source}).update(**{name: target})
            if count:
                report.moved[key] = count
        _achievements(source, target, report)
        source.is_active = False
        source.set_unusable_password()
        source.save(update_fields=["is_active", "password"])
        for token in OutstandingToken.objects.filter(user=source):
            BlacklistedToken.objects.get_or_create(token=token)
        if dry_run:
            transaction.set_rollback(True)
    return report
