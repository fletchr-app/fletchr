import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Value
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from . import audience

INVITE_LIFETIME = timedelta(days=14)
# Codes are read aloud, typed from a message and copied by hand, so no look-alikes: no 0 and O, no 1, I and L.
# 31 symbols; 12 of them are about 59 bits, plenty for a code that is single-use, short-lived and rate-limited.
INVITE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 12


def normalize_code(raw):
    """What was typed, as a code is stored: upper case, without spaces, dashes or other separators."""
    return "".join(c for c in raw.upper() if c.isalnum())


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("An email address is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_managed(self, name):
        """A profile a coach keeps for an archer without an account: nobody can sign in as it."""
        user = self.model(email=f"managed-{uuid.uuid4().hex}@managed.invalid", is_managed=True, is_active=False)
        user.set_unusable_password()
        user.save(using=self._db)
        user.profile.name = name
        # Nobody chooses for a profile without an account: its coaches see it, nobody else (like its sessions).
        user.profile.training_visibility = user.profile.equipment_visibility = audience.MINOR_DEFAULT
        user.profile.save()
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    # A profile that a coach keeps for an archer without an account. It has no password and an address
    # that cannot receive mail; when the archer joins, they take it over (see core/claims.py).
    is_managed = models.BooleanField(default=False)
    # Only matters while DJANGO_TEAM_CREATION_OPEN is 0: then only these accounts (and superusers) create teams.
    can_create_teams = models.BooleanField(default=False, help_text="May create teams while DJANGO_TEAM_CREATION_OPEN is 0")
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"
    objects = UserManager()

    def __str__(self):
        return self.email


def age_in_years(born, today=None):
    """Whole years since `born`, or None when it is not known."""
    if born is None:
        return None
    today = today or timezone.localdate()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def avatar_path(profile, filename):
    return f"avatars/{profile.user_id}/{uuid.uuid4().hex[:12]}.jpg"


class Profile(models.Model):
    class Hand(models.TextChoices):
        RIGHT = "right"
        LEFT = "left"

    class Units(models.TextChoices):
        METRIC = "metric"
        IMPERIAL = "imperial"

    class Gender(models.TextChoices):
        MALE = "male"
        FEMALE = "female"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    name = models.CharField(max_length=150, blank=True)
    dominant_hand = models.CharField(max_length=5, choices=Hand.choices, blank=True)
    dominant_eye = models.CharField(max_length=5, choices=Hand.choices, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    units = models.CharField(max_length=8, choices=Units.choices, default=Units.METRIC)
    # Video of an archer under 18 needs the consent of the parents. A coach records that it was given.
    video_consent_at = models.DateTimeField(null=True, blank=True)
    video_consent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # A JPEG of at most 512 px (core/avatar.py). A new name on every change, so a cached link never shows an old picture.
    avatar = models.FileField(upload_to=avatar_path, blank=True, max_length=200)
    avatar_updated_at = models.DateTimeField(null=True, blank=True)
    # What this person may upload, in MB (an admin sets it in the Django admin); empty follows the server's `MEDIA_QUOTA_BYTES`.
    media_quota_mb = models.PositiveIntegerField(null=True, blank=True, help_text="Empty: the server's default")
    # The visibility new sessions start with (specs/design/session-visibility.md).
    training_visibility = models.CharField(max_length=10, choices=audience.CHOICES, default=audience.DEFAULT)
    # Whether the person set `training_visibility` / `equipment_visibility` themselves. Until then a date of birth under
    # 18 lowers the default (`lower_defaults_for_minor`).
    training_visibility_chosen = models.BooleanField(default=False, db_default=False)
    equipment_visibility_chosen = models.BooleanField(default=False, db_default=False)
    # Who sees this person's name and picture in the team roster (not their training data, that is `training_visibility`).
    visibility = models.CharField(max_length=10, choices=audience.CHOICES, default=audience.PROFILE_DEFAULT)
    # Who sees their bows, arrows and the equipment on shared sessions (specs/design/one-profile.md). Coaches always do.
    equipment_visibility = models.CharField(max_length=10, choices=audience.CHOICES, default=audience.DEFAULT)
    # Which notifications this person wants (push/notify.py). One choice for all their phones.
    push_notes = models.BooleanField(default=True)
    push_evaluations = models.BooleanField(default=True)
    push_team = models.BooleanField(default=True)
    push_thumbs = models.BooleanField(default=True)
    push_comments = models.BooleanField(default=True)
    push_friends = models.BooleanField(default=True)
    push_badges = models.BooleanField(default=True)
    push_homework = models.BooleanField(default=True, db_default=True)
    # Details for competitions (#228), seen by the person and the coaches of their teams only, whatever `visibility` says.
    # Their memberships of associations are `Affiliation` rows.
    bow_types = models.JSONField(default=list, db_default=Value([], output_field=models.JSONField()), blank=True, help_text="Bow types competed with (equipment.Bow types), no doubles")
    gender = models.CharField(max_length=6, choices=Gender.choices, blank=True, db_default="")
    draw_length = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)], help_text="The archer's draw length in inches"
    )

    def __str__(self):
        return display_name(self.user)

    def save(self, *args, **kwargs):
        lowered = self.lower_defaults_for_minor()
        if lowered and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = {*kwargs["update_fields"], *lowered}
        super().save(*args, **kwargs)

    def lower_defaults_for_minor(self):
        """An archer under 18 starts at `audience.MINOR_DEFAULT` for training and equipment: a default above it that
        they did not choose is lowered, whoever saves the date of birth (Settings, a coach, a claim, the admin).
        A later adult date does not raise it again. Returns the names of the fields it changed."""
        if self.age is None or self.age >= 18:
            return []
        lowered = []
        for field in ("training_visibility", "equipment_visibility"):
            if not getattr(self, f"{field}_chosen") and audience.wider(getattr(self, field), audience.MINOR_DEFAULT):
                setattr(self, field, audience.MINOR_DEFAULT)
                lowered.append(field)
        return lowered

    @property
    def age(self):
        return age_in_years(self.date_of_birth)

    @property
    def media_quota_bytes(self) -> int:
        """What this person may have uploaded (counted on who uploaded: `Media.uploaded_by`)."""
        return settings.MEDIA_QUOTA_BYTES if self.media_quota_mb is None else self.media_quota_mb * 1024 * 1024

    @property
    def media_used_bytes(self) -> int:
        return self.user.uploaded_media.aggregate(total=models.Sum("size"))["total"] or 0

    @property
    def video_allowed(self) -> bool:
        """Adults, and archers whose age is not known (nothing says they are young), may be filmed; archers under 18 need consent on record."""
        return self.age is None or self.age >= 18 or self.video_consent_at is not None

    @property
    def avatar_allowed(self) -> bool:
        """A picture shows a face, so for an archer under 18 it waits for the consent on record (until the legal review, #63, says otherwise)."""
        return self.video_allowed


class Club(models.Model):
    """An archery club (#229), from a list that grows as people add to it. A new club is unconfirmed: only the person who
    made it and their teammates find it in the search, until we confirm it in the admin (or merge it into another)."""

    name = models.CharField(max_length=150)
    country = models.CharField(max_length=2, help_text="ISO 3166 code, from shared/countries.json")
    town = models.CharField(max_length=100)
    associations = models.JSONField(default=list, blank=True, help_text="Keys from shared/associations.json")
    confirmed = models.BooleanField(default=False, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "town"]

    def __str__(self):
        return f"{self.name} ({self.town})"


MAX_AFFILIATIONS = 10  # rows per person


class Affiliation(models.Model):
    """A person's membership of an association (#228) and a club (#229), with their licence number there. A person may
    be in several; the first by `position` is the one lists show. Seen like the details on `Profile`: the person and
    their coaches; the club itself also by whoever sees the person's name."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="affiliations")
    position = models.PositiveSmallIntegerField(default=0)
    association = models.CharField(max_length=20, blank=True, help_text="Key from shared/associations.json; empty with a club only")
    club = models.ForeignKey(Club, on_delete=models.SET_NULL, null=True, blank=True, related_name="affiliations")
    licence_number = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["position", "pk"]
        # Rows without a club are checked by the serializer: in SQLite every NULL is a value of its own.
        constraints = [
            models.UniqueConstraint(fields=["user", "association", "club"], condition=models.Q(club__isnull=False), name="one_row_per_association_and_club")
        ]

    def __str__(self):
        return " ".join(str(p) for p in (self.association, self.club, self.licence_number) if p)


class ClassOverride(models.Model):
    """A class a coach set for an archer for one season (#230), instead of the one calculated (core/archer_class.py):
    an archer who competes in an older class. It ends with the season. Seen like the details: the archer and their coaches."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="class_overrides")
    table = models.CharField(max_length=10, help_text="Key of the table in shared/archer-classes.json")
    season = models.PositiveSmallIntegerField(help_text="The year the season is named after (DSB sport year 2027 from 01.10.2026)")
    class_key = models.CharField(max_length=20, help_text="Key of the class in the table")
    set_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    set_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "table", "season"], name="one_class_per_table_and_season")]

    def __str__(self):
        return f"{self.table} {self.season} {self.class_key}"


@receiver(post_delete, sender=Profile)
def remove_avatar_file(sender, instance, **kwargs):
    """The file goes when the row goes, however it is deleted (account, team with managed profiles, admin)."""
    if instance.avatar:
        field = instance.avatar
        transaction.on_commit(lambda: field.storage.delete(field.name))  # not if the deletion is rolled back


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


def display_name(user):
    """The name to show for a user. Every account has one; the part of the email before the `@` is the last resort
    (the same rule as a new Google account), never the whole address."""
    return user.profile.name or user.email.split("@")[0]


class Role(models.TextChoices):
    ARCHER = "archer"
    COACH = "coach"
    ADMIN = "admin"


# Roles that may see the training data of the archers in a team.
COACH_ROLES = (Role.COACH, Role.ADMIN)


class Team(models.Model):
    name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    # Off by default, so a team of young archers does not get a table that puts them in order. An admin turns it on.
    show_ranking = models.BooleanField(default=False)
    # The club the team belongs to (#229), set by an admin. Its archers get a membership row with it (core/clubs.py).
    club = models.ForeignKey("Club", on_delete=models.SET_NULL, null=True, blank=True, related_name="teams")

    def __str__(self):
        return self.name


class TeamMember(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=Role.choices)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["team", "user"], name="one_membership_per_team")]

    def __str__(self):
        return f"{self.user} in {self.team} ({self.role})"


def new_invite_code():
    return "".join(secrets.choice(INVITE_ALPHABET) for _ in range(CODE_LENGTH))


def default_invite_expiry():
    return timezone.now() + INVITE_LIFETIME


class Invite(models.Model):
    """Single-use code that adds someone to a team with the given role."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="invites")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.ARCHER)
    code = models.CharField(max_length=20, unique=True, default=new_invite_code)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_invite_expiry)
    used_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    used_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_usable(self):
        return self.used_at is None and self.expires_at > timezone.now()

    def __str__(self):
        return f"{self.code} -> {self.team} ({self.role})"


class ClaimCode(models.Model):
    """Single-use code with which an archer takes over a profile that a coach keeps for them."""

    profile = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="claim_codes")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="claim_codes")
    code = models.CharField(max_length=20, unique=True, default=new_invite_code)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_invite_expiry)

    @property
    def is_usable(self):
        return self.expires_at > timezone.now()

    def __str__(self):
        return f"{self.code} -> {self.profile} in {self.team}"


class SocialIdentity(models.Model):
    """The way a provider (Google, later Apple) knows an account: its subject ID. No token, no email, no name."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_identities")
    provider = models.CharField(max_length=20)
    subject = models.CharField(max_length=255, help_text="The `sub` of the provider's ID token. Never changes for a person")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "subject"], name="one_account_per_identity"),
            models.UniqueConstraint(fields=["user", "provider"], name="one_identity_per_provider"),  # ADR 0013
        ]

    def __str__(self):
        return f"{self.provider} {self.subject} -> {self.user}"


class PasswordReset(models.Model):
    """A code mailed to someone who forgot their password. Only a hash of the code is kept."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="password_resets")
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0, help_text="Wrong codes typed for this account since it was created")

    def __str__(self):
        return f"reset for {self.user} ({self.created_at:%Y-%m-%d %H:%M})"


class RotatedRefresh(models.Model):
    """A refresh token that was just swapped for a new one. It still works once more for a short while (core/tokens.py):
    the answer to the first refresh can get lost, and the phone would be signed out for good. Gone when the user is signed out everywhere."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rotated_refreshes")
    jti = models.CharField(max_length=255, unique=True)
    rotated_at = models.DateTimeField(default=timezone.now, db_index=True)

    def __str__(self):
        return f"rotated {self.jti[:8]} of {self.user}"


class EmailChange(models.Model):
    """A new address waiting for its code (ADR 0013): it becomes the login only once the code mailed to it is typed. Only a hash of the code is kept."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_changes")
    new_email = models.EmailField()
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0, help_text="Wrong codes typed for this account since it was created")

    def __str__(self):
        return f"{self.user} -> {self.new_email} ({self.created_at:%Y-%m-%d %H:%M})"


class Tombstone(models.Model):
    """A photo, video, note, evaluation, checklist or homework that was deleted, for the phone of `owner`, who may have a copy and drops it.

    Only the id and the time are kept, for everyone who could read the item (see `core.tombstones.forget`).
    Sessions have their own (`SessionTombstone`), because they can also be merged into another one.
    """

    class Kind(models.TextChoices):
        MEDIA = "media"
        NOTE = "note"
        EVALUATION = "evaluation"
        CHECKLIST = "checklist"
        HOMEWORK = "homework"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    uid = models.UUIDField(help_text="The id of a photo or video, the uid of a note, an evaluation, a checklist or homework")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "uid", "owner"], name="one_tombstone_per_item_and_owner")]

    def __str__(self):
        return f"{self.kind} {self.uid} gone for {self.owner_id}"


class Friendship(models.Model):
    """Two archers who are friends (specs/design/friends.md). A request until the person asked accepts it
    (`accepted_at` set). One row per pair, whoever asked: crossing requests cannot make two."""

    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_sent")
    to_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_requests_received")
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(models.functions.Least("from_user", "to_user"), models.functions.Greatest("from_user", "to_user"), name="one_friendship_per_pair"),
            models.CheckConstraint(condition=~models.Q(from_user=models.F("to_user")), name="no_friendship_with_oneself"),
        ]

    def __str__(self):
        return f"{self.from_user_id} -> {self.to_user_id}" + ("" if self.accepted_at else " (asked)")


class Block(models.Model):
    """`blocker` blocked `blocked` (specs/design/blocking.md). Works both ways and only outside shared teams: see
    `access.shut_out`. One row per direction, so each side can lift only their own."""

    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="one_block_per_direction"),
            models.CheckConstraint(condition=~models.Q(blocker=models.F("blocked")), name="no_block_of_oneself"),
        ]

    def __str__(self):
        return f"{self.blocker_id} blocks {self.blocked_id}"
