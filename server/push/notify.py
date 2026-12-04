"""Which events send a notification, to whom, and what it says. See specs/design/push-notifications.md.

The texts are generic on purpose: the lock screen and Google never see a note, a name or a team. The data carries ids only.
Everything here runs after the commit and swallows every failure: saving must work whatever Firebase or Apple does.
"""
import logging
import time
from datetime import timedelta

from django.db import transaction
from django.utils import timezone, translation
from django.utils.translation import gettext

from core.models import COACH_ROLES, TeamMember

from . import apns, fcm
from .models import Device

log = logging.getLogger(__name__)

GROUP_BUDGET_S = 15  # one event for many people (homework for a team), all of them together
BUDGET_S = 5  # all devices of one event together; what is left over is dropped
STALE_AFTER = timedelta(days=270)  # Google treats a token that was not used for this long as stale

REQUEST_EVERY = timedelta(days=1)  # at most one friend request push per pair in this time

NOTE, EVALUATION, TEAM, THUMB, COMMENT = "note", "evaluation", "team", "thumb", "comment"
FRIEND_REQUEST, FRIEND_ACCEPTED = "friend_request", "friend_accepted"
BADGE = "badge"
CLUB = "club"
HOMEWORK = "homework"
# The Profile switch of each type, and the Android channel it shows in (the app creates the channels).
SWITCH = {
    NOTE: "push_notes", EVALUATION: "push_evaluations", TEAM: "push_team", THUMB: "push_thumbs", COMMENT: "push_comments",
    FRIEND_REQUEST: "push_friends", FRIEND_ACCEPTED: "push_friends", BADGE: "push_badges", CLUB: "push_team",
    HOMEWORK: "push_homework",
}
CHANNEL = {
    NOTE: "notes", EVALUATION: "evaluations", TEAM: "team", THUMB: "thumbs", COMMENT: "comments",
    FRIEND_REQUEST: "friends", FRIEND_ACCEPTED: "friends", BADGE: "badges", CLUB: "team",
    HOMEWORK: "homework",
}


def _texts(kind):
    """Title and body, looked up when called, so they follow the language that is active."""
    return {
        NOTE: (gettext("New note from your coach"), gettext("Tap to read it.")),
        EVALUATION: (gettext("New evaluation"), gettext("Your coach shared an evaluation with you.")),
        TEAM: (gettext("Someone joined your team"), gettext("Tap to see your team.")),
        THUMB: (gettext("Thumbs up for your session"), gettext("Tap to see who.")),
        COMMENT: (gettext("New comment on your session"), gettext("Tap to read the comment.")),
        FRIEND_REQUEST: (gettext("New friend request"), gettext("Tap to see it.")),
        FRIEND_ACCEPTED: (gettext("Friend request accepted"), gettext("Tap to see the profile.")),
        BADGE: (gettext("You received a badge"), gettext("Tap to see your badges.")),
        CLUB: (gettext("Your team changed its club"), gettext("Your membership moved with it. Tap to see your profile.")),
        HOMEWORK: (gettext("New homework from your coach"), gettext("Tap to see it.")),
    }[kind]


def _tag_id(kind, data):
    """What the phone groups by: the next notification with the same tag replaces the one before."""
    for key in (kind, "session", "team", "request", "friend"):
        if data.get(key):
            return data[key]
    return ""


def _message(kind, data, language):
    with translation.override(language if language else "en"):
        title, body = _texts(kind)
    return {
        "notification": {"title": title, "body": body},
        "android": {
            "ttl": "604800s",
            "notification": {"channel_id": CHANNEL[kind], "tag": f"{kind}-{_tag_id(kind, data)}"},
        },
        "data": {"type": kind, **{k: str(v) for k, v in data.items() if v not in (None, "")}},
    }


def _apns_message(kind, data, language):
    """The same notification for an iPhone: `aps` for what is shown, our data next to it (ids only). No channel on iOS."""
    with translation.override(language if language else "en"):
        title, body = _texts(kind)
    return {"aps": {"alert": {"title": title, "body": body}, "sound": "default"}, "type": kind, **{k: str(v) for k, v in data.items() if v not in (None, "")}}


def _send_one(device, kind, data):
    """One device through the sender of its platform; GONE, OK or FAILED. A platform whose sender is off is skipped (the row stays)."""
    if device.platform == Device.IOS:
        if not apns.available():
            return apns.FAILED
        return apns.send(device.token, _apns_message(kind, data, device.language), collapse_id=f"{kind}-{_tag_id(kind, data)}")
    if not fcm.available():
        return fcm.FAILED
    return fcm.send(device.token, _message(kind, data, device.language))


def _send_all(user_id, kind, data, deadline=None):
    from core.models import User

    try:
        user = User.objects.select_related("profile").filter(pk=user_id, is_active=True, is_managed=False).first()
        if user is None or not getattr(user.profile, SWITCH[kind]) or not (fcm.available() or apns.available()):
            return
        Device.objects.filter(user=user, last_seen_at__lt=timezone.now() - STALE_AFTER).delete()
        data = {**data, "user": user.pk}
        deadline = deadline or time.monotonic() + BUDGET_S
        for device in Device.objects.filter(user=user):
            if time.monotonic() > deadline:
                log.warning("Push budget used up, devices of user %s skipped", user.pk)
                break
            if _send_one(device, kind, data) == fcm.GONE:
                device.delete()
    except Exception:
        log.exception("Could not send a push notification")


def notify(user_id, kind, **data):
    """Tell one person about an event, after the transaction that caused it has committed. Never raises."""
    transaction.on_commit(lambda: _send_all(user_id, kind, data))


def note_readable_by_archer(note):
    """Whether the archer can read the note now: shared, and not hidden by the other rules of `visible_notes` (their own notes do not count)."""
    from notes.access import visible_notes
    from notes.models import Note

    return (
        note.pk is not None
        and note.author_id != note.archer_id
        and note.visibility == Note.Visibility.SHARED
        and visible_notes(note.archer).filter(pk=note.pk).exists()
    )


def note_saved(note, was_readable):
    """After a save: only the change from "the archer cannot read it" to "can" sends, so a repeated PUT or an edit does not."""
    if not was_readable and note_readable_by_archer(note):
        notify(note.archer_id, NOTE, note=note.pk, session=note.session_id, media=note.media_id, event=note.event_id)


def evaluation_shared(evaluation):
    return evaluation.kind == "coach" and evaluation.visibility == "shared" and evaluation.author_id != evaluation.archer_id


def evaluation_saved(evaluation, was_shared):
    if not was_shared and evaluation_shared(evaluation):
        notify(evaluation.archer_id, EVALUATION, evaluation=evaluation.pk, team=evaluation.team_id)


def code_used(created_by_id, team, user):
    """Someone used an invite or claim code: its creator hears of it, if they still coach the team."""
    if created_by_id is None or created_by_id == user.pk:
        return
    if TeamMember.objects.filter(team=team, user_id=created_by_id, role__in=COACH_ROLES).exists():
        notify(created_by_id, TEAM, team=team.pk)


def thumb_given(session, user):
    """A new thumbs up (not a repeated one): the owner hears of it, unless it is their own. One notification per session
    on the phone: the tag makes the next one replace it."""
    if session.owner_id != user.pk:
        notify(session.owner_id, THUMB, session=session.pk)


def comment_written(comment, session):
    if session.owner_id != comment.author_id:
        notify(session.owner_id, COMMENT, session=session.pk, comment=comment.pk)


def friend_asked(friendship):
    """A new friend request: the person asked hears of it, at most once a day from the same person (asking again after a
    decline or a take-back sends nothing new that day). Generic text, the data has the request id only."""
    from .models import RequestNotice

    now = timezone.now()
    notice = RequestNotice.objects.filter(asker_id=friendship.from_user_id, asked_id=friendship.to_user_id).first()
    if notice and now - notice.sent_at < REQUEST_EVERY:
        return
    RequestNotice.objects.update_or_create(asker_id=friendship.from_user_id, asked_id=friendship.to_user_id, defaults={"sent_at": now})
    notify(friendship.to_user_id, FRIEND_REQUEST, request=friendship.pk)


def friend_accepted(friendship):
    """A request was accepted (also by asking back): the one who asked hears of it. The data has the new friend's id."""
    notify(friendship.from_user_id, FRIEND_ACCEPTED, friend=friendship.to_user_id)


def badge_awarded(badge, archer):
    """A coach awarded a badge: the archer hears of it (a profile without an account has no phone). The data has the badge id."""
    notify(archer.pk, BADGE, badge=badge.pk)


def club_changed(user_id, team):
    """The team's admin moved the archer's row to the team's new club (not a merge in the admin). The data has the team id."""
    notify(user_id, CLUB, team=team.pk)


def homework_given(rows, coach):
    """New homework, for one archer or many: each hears of theirs, except a coach who gave it to themselves. The data has the uid."""
    people = [(h.archer_id, h.uid) for h in rows if h.archer_id != coach.pk]

    def send():
        deadline = time.monotonic() + GROUP_BUDGET_S
        for archer_id, uid in people:
            _send_all(archer_id, HOMEWORK, {"homework": uid}, deadline)

    if people:
        transaction.on_commit(send)
