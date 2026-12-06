"""Everything the server holds about one user, as one document (GDPR right of access and portability)."""

from django.db.models import Q
from django.utils import timezone

from achievements.models import Achievement
from badges.models import BadgeAward
from checklists.models import Checklist
from core.models import Block, Club, Friendship, TeamMember, display_name
from evaluations.defaults import localize
from evaluations.models import Evaluation
from equipment.models import ArrowSet, Bow, Setup
from equipment.serializers import ArrowSetRevisionSerializer, ArrowSetSerializer, BowRevisionSerializer, BowSerializer
from homework.models import Homework
from notes.models import Note
from training.models import Comment, Thumb, TrainingSession
from training.serializers import SessionSerializer

from . import media_zip
from .media_zip import file_name, media_of

FORMAT_VERSION = 1


def _equipment(owner, model, serializer, revision_serializer):
    items = []
    for item in model.objects.filter(owner=owner).select_related("current_revision").order_by("created_at", "id"):
        data = dict(serializer(item).data)
        data["revisions"] = revision_serializer(item.revisions.order_by("number"), many=True).data
        items.append(data)
    return items


def _event(event):
    return None if event is None else {"id": str(event.pk), "name": event.name, "kind": event.kind, "start": event.start}


def _note(note, **extra):
    return {
        "id": note.pk,
        "team": note.team.name if note.team else None,  # none for a note about yourself
        "session": note.session_id,
        "event": _event(note.event),
        "at": note.at,
        "end": note.end_id,
        "media": str(note.media_id) if note.media_id else None,
        "frame": note.frame,
        "time_ms": note.time_ms,
        "drawing": note.drawing,
        "body": note.body,
        "visibility": note.visibility,
        "created_at": note.created_at,
        "updated_at": note.updated_at,
        **extra,
    }


def _media(media):
    return {
        "id": str(media.pk),
        "kind": media.kind,
        "file": file_name(media),  # the name in the zip of the files
        "session": media.session_id,
        "event": _event(media.event),
        "taken_at": media.taken_at,
        "width": media.width,
        "height": media.height,
        "duration_ms": media.duration_ms,
        "capture_fps": media.capture_fps,
        "frame_count": media.frame_count,
        "bytes": media.size,
        "note": media.note,
        "visibility": media.visibility,  # only for a clip in no session; null follows `profile.training_visibility`
        "added_by": display_name(media.uploaded_by) if media.uploaded_by else None,
        "created_at": media.created_at,
    }


def _evaluation(ev):
    labels = {c["key"]: c["label"] for c in localize(ev.template_version.criteria)}
    return {
        "id": ev.pk,
        "team": ev.team.name,
        "kind": ev.kind,
        "date": ev.date,
        "form": {"name": ev.template_version.name, "version": ev.template_version.number, "scale": ev.template_version.scale},
        "author": display_name(ev.author) if ev.author else "Former coach",
        "about": display_name(ev.archer),
        "visibility": ev.visibility,
        "comment": ev.comment,
        "goals": ev.goals,
        "scores": [
            {
                "criterion": s.criterion,
                "label": labels.get(s.criterion, s.criterion),
                "rating": s.rating,
                "comment": s.comment,
                "media": str(s.media_id) if s.media_id else None,
                "frame": s.frame,
                "time_ms": s.time_ms,
            }
            for s in ev.scores.all()
        ],
        "created_at": ev.created_at,
        "updated_at": ev.updated_at,
    }


def _evaluations(**filters):
    return Evaluation.objects.filter(**filters).select_related("team", "author__profile", "archer__profile", "template_version").prefetch_related("scores").order_by("date", "id")


def _checklist(c):
    entries = {e.item: e for e in c.entries.all()}
    notes = {n.section: n for n in c.notes.all()}
    return {
        "name": c.name,
        "team": c.team.name,
        "assigned_by": display_name(c.assigned_by) if c.assigned_by else "Former coach",
        "assigned_at": c.created_at,
        "finished_at": c.finished_at,
        "sections": [
            {
                "title": s["title"],
                "remarks": notes[s["key"]].remarks if s["key"] in notes else "",
                "work_on": notes[s["key"]].work_on if s["key"] in notes else "",
                "items": [
                    {
                        "title": i["title"],
                        "done": entries[i["key"]].done if i["key"] in entries else False,
                        "value": entries[i["key"]].value if i["key"] in entries else "",
                        "ticked_by": display_name(entries[i["key"]].ticked_by) if i["key"] in entries and entries[i["key"]].ticked_by else None,
                        "ticked_at": entries[i["key"]].ticked_at if i["key"] in entries else None,
                    }
                    for i in s["items"]
                ],
            }
            for s in c.sections
        ],
    }


def export_user_data(user) -> dict:
    sessions = (
        TrainingSession.objects.filter(owner=user)
        .select_related("owner__profile", "setup__bow_revision", "setup__arrow_set_revision", "event__team")
        .prefetch_related("ends__shots", "volume_entries")
        .order_by("started_at")
    )
    # Coach notes about the user, the coach-only ones included: they are data about this person. What a
    # coach keeps private, for themselves, is left out; it is in that coach's own export.
    about = Note.objects.filter(archer=user).exclude(visibility=Note.Visibility.PRIVATE).select_related("team", "author__profile").order_by("created_at")
    wrote = Note.objects.filter(author=user).select_related("team", "archer__profile").order_by("created_at")
    profile = user.profile
    return {
        "format_version": FORMAT_VERSION,
        "exported_at": timezone.now(),
        "account": {"id": user.pk, "email": user.email, "date_joined": user.date_joined},
        "profile": {
            "name": profile.name,
            "dominant_hand": profile.dominant_hand,
            "dominant_eye": profile.dominant_eye,
            "date_of_birth": profile.date_of_birth,
            "affiliations": [
                {"association": a.association, "club": a.club and {"name": a.club.name, "town": a.club.town, "country": a.club.country}, "licence_number": a.licence_number}
                for a in user.affiliations.select_related("club")
            ],
            "clubs_created": [{"name": c.name, "town": c.town, "country": c.country, "confirmed": c.confirmed} for c in Club.objects.filter(created_by=user)],
            "class_overrides": [
                {"table": o.table, "season": o.season, "class": o.class_key, "set_at": o.set_at}
                for o in user.class_overrides.order_by("season", "table")
            ],
            "bow_types": profile.bow_types,
            "gender": profile.gender,
            "draw_length": profile.draw_length,
            "units": profile.units,
            "training_visibility": profile.training_visibility,
            "visibility": profile.visibility,
            "equipment_visibility": profile.equipment_visibility,
            "push_notes": profile.push_notes,
            "push_evaluations": profile.push_evaluations,
            "push_team": profile.push_team,
            "push_thumbs": profile.push_thumbs,
            "push_comments": profile.push_comments,
            "push_friends": profile.push_friends,
            "push_badges": profile.push_badges,
            "push_homework": profile.push_homework,
            "avatar": media_zip.AVATAR_NAME if profile.avatar else None,  # the name in the zip of the files
            "avatar_updated_at": profile.avatar_updated_at,
            "video_consent_at": profile.video_consent_at,
            "video_consent_by": display_name(profile.video_consent_by) if profile.video_consent_by else None,
        },
        "devices": [  # the phones that get notifications; the token is an address, not part of the export
            {"platform": d.platform, "app_id": d.app_id, "language": d.language, "created_at": d.created_at, "last_seen_at": d.last_seen_at}
            for d in user.push_devices.order_by("created_at")
        ],
        "sign_in": [  # how Google or Apple knows this account; no token is kept
            {"provider": i.provider, "subject": i.subject, "created_at": i.created_at}
            for i in user.social_identities.order_by("created_at", "id")
        ],
        "teams": [
            {"team": m.team.name, "role": m.role, "also_shoots": m.also_shoots, "joined_at": m.joined_at}
            for m in TeamMember.objects.filter(user=user).select_related("team").order_by("joined_at")
        ],
        "equipment": {
            "bows": _equipment(user, Bow, BowSerializer, BowRevisionSerializer),
            "arrow_sets": _equipment(user, ArrowSet, ArrowSetSerializer, ArrowSetRevisionSerializer),
            "setups": [
                {
                    "id": s.pk,
                    "bow_revision": s.bow_revision_id,
                    "arrow_set_revision": s.arrow_set_revision_id,
                    "created_at": s.created_at,
                }
                for s in Setup.objects.filter(owner=user).order_by("created_at")
            ],
        },
        "sessions": SessionSerializer(sessions, many=True).data,
        "media": [_media(m) for m in media_of(user).select_related("uploaded_by__profile")],
        # Evaluations about the user, the coach-only ones included (data about this person), and those the user wrote about others.
        "evaluations_about_me": [_evaluation(e) for e in _evaluations(archer=user)],
        "evaluations_i_wrote": [_evaluation(e) for e in _evaluations(author=user).exclude(archer=user)],
        # Checklists the coaches keep about the user, with every answer (#178).
        "checklists": [
            _checklist(c)
            for c in Checklist.objects.filter(archer=user).select_related("team", "assigned_by__profile").prefetch_related("entries__ticked_by__profile", "notes").order_by("created_at")
        ],
        # Homework the coaches gave the user, with the days it was done (#177).
        "homework": [
            {
                "title": h.title,
                "description": h.description,
                "link": h.link,
                "team": h.team.name,
                "given_by": display_name(h.created_by) if h.created_by else "Former coach",
                "starts_on": h.starts_on,
                "due_on": h.due_on,
                "per_week": h.per_week,
                "done_on": [{"day": t.day, "comment": t.comment} for t in h.ticks.all()],
            }
            for h in Homework.objects.filter(archer=user).select_related("team", "created_by__profile").prefetch_related("ticks").order_by("created_at")
        ],
        # Badges the coaches awarded the user (#194).
        "badges": [
            {
                "name": a.badge.name,
                "description": a.badge.description,
                "team": a.badge.team.name,
                "awarded_by": display_name(a.awarded_by) if a.awarded_by else "Former coach",
                "awarded_at": a.awarded_at,
            }
            for a in BadgeAward.objects.filter(archer=user).select_related("badge__team", "awarded_by__profile")
        ],
        # Achievements Fletchr awarded for the user's sessions (#213).
        "achievements": [
            {"key": a.key, "reached_at": a.reached_at, "session": a.session_id}
            for a in Achievement.objects.filter(user=user)
        ],
        "notes_about_me": [
            _note(n, author=display_name(n.author) if n.author else "Former coach") for n in about
        ],
        "notes_i_wrote": [_note(n, about=display_name(n.archer)) for n in wrote],
        # Comments and thumbs up under the user's own sessions (data about their sessions), and those the user gave others.
        "comments_on_my_sessions": [
            {"session": c.session_id, "author": display_name(c.author), "text": c.text, "created_at": c.created_at}
            for c in Comment.objects.filter(session__owner=user).select_related("author__profile").order_by("created_at")
        ],
        "thumbs_on_my_sessions": [
            {"session": t.session_id, "by": display_name(t.user), "created_at": t.created_at}
            for t in Thumb.objects.filter(session__owner=user).select_related("user__profile").order_by("created_at")
        ],
        "comments_i_wrote": [
            {"session_of": display_name(c.session.owner), "session_started_at": c.session.started_at, "text": c.text, "created_at": c.created_at}
            for c in Comment.objects.filter(author=user).exclude(session__owner=user).select_related("session__owner__profile").order_by("created_at")
        ],
        "thumbs_i_gave": [
            {"session_of": display_name(t.session.owner), "session_started_at": t.session.started_at, "created_at": t.created_at}
            for t in Thumb.objects.filter(user=user).exclude(session__owner=user).select_related("session__owner__profile").order_by("created_at")
        ],
        "friends": [
            {
                "person": display_name(f.to_user if f.from_user_id == user.pk else f.from_user),
                "asked_by": "me" if f.from_user_id == user.pk else "them",
                "asked_at": f.created_at,
                "accepted_at": f.accepted_at,
            }
            for f in Friendship.objects.filter(Q(from_user=user) | Q(to_user=user)).select_related("from_user__profile", "to_user__profile").order_by("created_at")
        ],
        # Only the blocks you made: who blocked you is their private decision (specs/design/blocking.md).
        "blocked": [
            {"person": display_name(b.blocked), "blocked_at": b.created_at}
            for b in Block.objects.filter(blocker=user).select_related("blocked__profile").order_by("created_at")
        ],
    }
