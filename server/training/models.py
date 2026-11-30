import uuid
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core import audience
from core.access import archers_visible_to, shut_out, teammates_of
from core.friends import adult_born_before, friends_of
from core.audience import at_least


def validate_time_zone(name):
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValidationError("Unknown time zone: %(name)s", params={"name": name})


class TrainingSlot(models.Model):
    """A weekly training of a team. Its occurrences are computed (training/schedule.py), not stored."""

    id = models.UUIDField(primary_key=True, editable=False)
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="slots")
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)], help_text="0 is Monday, 6 is Sunday")
    start_time = models.TimeField(help_text="Local time in `time_zone`")
    end_time = models.TimeField(help_text="Local time in `time_zone`, after the start (no training over midnight)")
    time_zone = models.CharField(max_length=64, validators=[validate_time_zone], help_text="IANA name, e.g. Europe/Berlin")
    location = models.CharField(max_length=150, blank=True)
    name = models.CharField(max_length=100, blank=True, help_text="For example Squad")
    valid_from = models.DateField(help_text="The first day this slot applies")
    valid_until = models.DateField(null=True, blank=True, help_text="The last day this slot applies; empty for no end")
    pause_from = models.DateField(null=True, blank=True, help_text="First day of a pause (holidays), with `pause_until`")
    pause_until = models.DateField(null=True, blank=True, help_text="Last day of a pause")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")), name="slot_end_after_start")]

    def __str__(self):
        return f"{self.team} {self.name or self.weekday} {self.start_time:%H:%M}"


class TrainingEvent(models.Model):
    """A training, competition or camp of a team: an occurrence of a slot that was made real (linked, cancelled or
    moved), or a one-off. Sessions, notes and media point at it as a label; there is no shared session."""

    class Kind(models.TextChoices):
        TRAINING = "training"
        COMPETITION = "competition"
        CAMP = "camp"

    id = models.UUIDField(primary_key=True, editable=False)
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=11, choices=Kind.choices, default=Kind.TRAINING)
    name = models.CharField(max_length=150, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField(help_text="After the start; may be on another day")
    location = models.CharField(max_length=150, blank=True)
    time_zone = models.CharField(max_length=64, validators=[validate_time_zone], help_text="IANA name the times are shown in")
    slot = models.ForeignKey(TrainingSlot, null=True, blank=True, on_delete=models.SET_NULL, related_name="events")
    date = models.DateField(null=True, blank=True, help_text="The occurrence date in the time zone of the slot; empty for a one-off")
    cancelled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start"]
        constraints = [
            models.UniqueConstraint(fields=["slot", "date"], condition=models.Q(slot__isnull=False), name="one_event_per_occurrence"),
            models.CheckConstraint(
                condition=models.Q(slot__isnull=True, date__isnull=True) | models.Q(slot__isnull=False, date__isnull=False),
                name="event_slot_and_date_together",
            ),
            models.CheckConstraint(condition=models.Q(end__gt=models.F("start")), name="event_end_after_start"),
        ]

    def __str__(self):
        return f"{self.team} {self.name or self.kind} {self.start:%Y-%m-%d}"


# A session without `ended_at` counts as ending this long after it started: a coach's session that is never ended
# would overlap every later session (merge.py), and a forgotten one would never reach the feed (`finished`).
OPEN_SESSION_CAP = timedelta(hours=4)


class TrainingSessionQuerySet(models.QuerySet):
    def visible_to(self, viewer):
        """The sessions `viewer` may see: their own, and those of the archers they coach that are shared with coaches.
        Every route that shows someone else's training goes through this (or `Media.objects.visible_to`)."""
        shared = models.Q(owner__in=archers_visible_to(viewer), visibility__in=at_least("coaches"))
        return self.filter(models.Q(owner=viewer) | shared)

    def finished(self):
        """Sessions that are ended, or started more than `OPEN_SESSION_CAP` ago (a forgotten one counts as ended then).
        Teammates, friends and strangers see only these; coaches follow a session live (specs/design/friends.md)."""
        return self.filter(models.Q(ended_at__isnull=False) | models.Q(started_at__lt=timezone.now() - OPEN_SESSION_CAP))

    def shared_with(self, viewer):
        """Sessions teammates shared with the team and friends shared with friends, for the feed and its pages only (not
        statistics, notes or the other coach reads, which stay on `visible_to`). A teammate must show their name to the
        team: a card without a name says little. A friend always shows it (specs/design/friends.md). Profiles without an
        account never share. Only finished sessions (`finished`). The viewer's own sessions are not included."""
        team = models.Q(owner__in=teammates_of(viewer), owner__profile__visibility__in=at_least("team"), visibility__in=at_least("team"))
        friends = models.Q(owner__in=friends_of(viewer), visibility__in=at_least("friends"))
        return self.finished().filter(team | friends, owner__is_managed=False)

    def public(self):
        """Sessions shared with everyone that anyone signed in may read on the owner's profile page, never in the feed of
        strangers (specs/design/person-profile.md): the owner shows their name to everyone (otherwise a stranger cannot
        open the profile) and is not under 18 (the level is refused for minors, but a birth date can be corrected). Only
        finished sessions (`finished`)."""
        return self.finished().filter(
            visibility="everyone",
            owner__is_managed=False,
            owner__is_active=True,
            owner__profile__visibility="everyone",
        ).exclude(owner__profile__date_of_birth__gt=adult_born_before())

    def public_for(self, viewer):
        """`public` without the sessions of people behind a block (`shut_out`, specs/design/blocking.md)."""
        return self.public().exclude(owner__in=shut_out(viewer))

    def readable_by(self, viewer):
        """Everything `viewer` may read of other people's sessions as a teammate, friend or stranger (no coach read)."""
        return self.filter(models.Q(pk__in=self.shared_with(viewer).values("pk")) | models.Q(pk__in=self.public_for(viewer).values("pk")))


class TrainingSession(models.Model):
    """One day's shooting. The app creates the id, so it can build a session offline and upload it later."""

    class Type(models.TextChoices):
        SCORING = "scoring"
        VOLUME = "volume"
        TECHNIQUE = "technique"
        COMPETITION = "competition"

    class Environment(models.TextChoices):
        INDOOR = "indoor"
        OUTDOOR = "outdoor"

    id = models.UUIDField(primary_key=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="training_sessions")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    # Empty for a session a coach opened for the archer: the archer chooses when adding the first results.
    type = models.CharField(max_length=12, choices=Type.choices, blank=True)
    # Who created the session. Null for rows from before this field: treated as the owner.
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    environment = models.CharField(max_length=7, choices=Environment.choices, blank=True)
    location = models.CharField(max_length=150, blank=True)
    title = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    weather = models.CharField(max_length=150, blank=True)
    setup = models.ForeignKey("equipment.Setup", null=True, blank=True, on_delete=models.PROTECT, related_name="sessions")
    physical_rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    mental_rating = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    goals = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    # The team training this session was part of. Chosen by the archer; nothing links by time alone.
    event = models.ForeignKey(TrainingEvent, null=True, blank=True, on_delete=models.SET_NULL, related_name="sessions")
    # Who sees it (core/audience.py). Ends, shots and volume entries follow the session.
    visibility = models.CharField(max_length=10, choices=audience.CHOICES, default=audience.DEFAULT)
    created_at = models.DateTimeField(auto_now_add=True)
    # Bumped whenever an end or volume entry changes too, so a coach's live view can see activity.
    updated_at = models.DateTimeField(auto_now=True)

    objects = TrainingSessionQuerySet.as_manager()

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["owner", "visibility"])]

    def __str__(self):
        return f"{self.owner} {self.started_at:%Y-%m-%d}"


class SessionTombstone(models.Model):
    """A session id that is gone: merged into another session (`merged_into`), or deleted (null).
    Phones read these to replace or drop their copy, and writes to a merged id go to the winner."""

    id = models.UUIDField(primary_key=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    merged_into = models.ForeignKey(TrainingSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    at = models.DateTimeField(default=timezone.now)


class End(models.Model):
    """One pass: the arrows shot between two trips to the target."""

    id = models.UUIDField(primary_key=True, editable=False)
    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="ends")
    index = models.PositiveSmallIntegerField()
    distance_m = models.DecimalField(max_digits=5, decimal_places=1, validators=[MinValueValidator(0)])
    face = models.CharField(max_length=50, help_text="Slug from shared/target-faces.json")
    arrows_per_end = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["index"]
        constraints = [models.UniqueConstraint(fields=["session", "index"], name="unique_end_index")]


class Shot(models.Model):
    id = models.UUIDField(primary_key=True, editable=False)
    end = models.ForeignKey(End, on_delete=models.CASCADE, related_name="shots")
    index = models.PositiveSmallIntegerField()
    spot = models.PositiveSmallIntegerField(default=0)
    # Position inside the spot: x right, y up, 1 = outer edge of the outermost scoring ring. Empty for typed scores.
    x = models.FloatField(null=True, blank=True)
    y = models.FloatField(null=True, blank=True)
    # Worked out by the server from the position, or taken as typed when there is no position (is_manual).
    value = models.PositiveSmallIntegerField(null=True, blank=True)
    is_x = models.BooleanField(default=False)
    is_miss = models.BooleanField(default=False)
    is_manual = models.BooleanField(default=False)
    arrow_number = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["index"]
        constraints = [models.UniqueConstraint(fields=["end", "index"], name="unique_shot_index")]


class VolumeEntry(models.Model):
    """Arrows shot without scoring (blank bale, technique work)."""

    id = models.UUIDField(primary_key=True, editable=False)
    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="volume_entries")
    distance_m = models.DecimalField(max_digits=5, decimal_places=1, validators=[MinValueValidator(0)])
    arrow_count = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Thumb(models.Model):
    """A thumbs up for a session: one per person and session. Whoever can see the session may give one (see
    `social.py`); it goes with the session and with the person's account."""

    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="thumbs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="thumbs")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["session", "user"], name="one_thumb_per_person")]


class Comment(models.Model):
    """A comment under a session. No editing. Deleted with the session and with the author's account (unlike coach
    notes, which stay as written by a former coach): comments are chatter, not records."""

    MAX_LENGTH = 1000

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="session_comments")
    text = models.TextField(max_length=MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["session", "-created_at"])]
