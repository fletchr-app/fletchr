"""Who may add, change and delete photos and videos."""

from django.db.models import Q

from core.access import archers_visible_to, teammates_of
from core.friends import friends_of
from core.models import User
from core.claims import can_write_sessions_of

from .files import sign_link
from .models import Media


def visible_media(user):
    """The photos and clips of the archers whose training `user` may see, and that are shared with them."""
    return Media.objects.visible_to(user).select_related("owner__profile", "event__team")


def shared_media(user, public=True):
    """Photos and clips in sessions teammates or friends shared (`TrainingSession.objects.shared_with`) and in public
    sessions (`public_for`, without people behind a block), read only.
    Not those of an archer under 18 whose parents' consent is not on record (photos follow the rule of the profile
    picture, videos the rule for filming). Clips in no session are never shared with the team."""
    from training.models import TrainingSession

    owners = list(User.objects.filter(Q(pk__in=teammates_of(user)) | Q(pk__in=friends_of(user))).select_related("profile"))
    photos_ok = [o.pk for o in owners if o.profile.avatar_allowed]
    videos_ok = [o.pk for o in owners if o.profile.video_allowed]
    allowed = Q(kind=Media.Kind.PHOTO, owner__in=photos_ok) | Q(kind=Media.Kind.VIDEO, owner__in=videos_ok)
    shared = Q(allowed, session__in=TrainingSession.objects.shared_with(user))
    if not public:
        return Media.objects.filter(shared)
    everyone = Media.objects.filter(session__in=TrainingSession.objects.public_for(user))  # adults only: no consent needed
    return Media.objects.filter(shared | Q(pk__in=everyone.values("pk")))


def readable_media(user, public=True):
    """What `user` may look at: `visible_media` and `shared_media`. `public=False` leaves out the public sessions of
    strangers, for lists that are not about one session (otherwise they would hold every public photo of the server)."""
    return Media.objects.filter(Q(pk__in=Media.objects.visible_to(user).values("pk")) | Q(pk__in=shared_media(user, public).values("pk"))).select_related(
        "owner__profile", "event__team"
    )


def media_link(request, media, part) -> str:
    """A link to the file or the thumbnail that opens for an hour, for whoever asks."""
    return request.build_absolute_uri(f"/api/media/{media.pk}/{part}/?token={sign_link(media.pk, request.user.pk)}")


def can_add_for(user, owner) -> bool:
    """Yourself, or an archer you coach (a coach films technique and takes photos of their archers)."""
    return archers_visible_to(user).filter(pk=owner.pk).exists()


def can_change(user, media) -> bool:
    """The archer; whoever uploaded the clip (a coach keeps what they added, and loses it when the archer deletes it); a coach of a profile without an account."""
    return media.owner_id == user.pk or media.uploaded_by_id == user.pk or can_write_sessions_of(user, media.owner)
