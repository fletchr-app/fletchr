import django_filters
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Tombstone, User
from core.tombstones import forget
from notes.views import readers_with_a_copy
from training.merge import resolve_session_id
from training.models import TrainingSession
from training.schedule import rows_of_session

from .access import can_add_for, can_change, readable_media, visible_media
from .files import read_link, serve
from .models import Media
from .moves import move_to_session
from .serializers import MediaSerializer, MediaWriteSerializer


def get_media(request, media_id, write=False):
    """Clips of archers you can't see are 404. Ones you can see but may not change are read-only. A teammate reads the
    clips of a session shared with the team, and changes none."""
    media = (visible_media if write else readable_media)(request.user).filter(pk=media_id).first()
    if media is None:
        raise NotFound()
    if write and not can_change(request.user, media):
        raise PermissionDenied(gettext("Only the archer or whoever added it can change a photo or video"))
    return media


class MediaFilter(django_filters.FilterSet):
    without_session = django_filters.BooleanFilter(
        field_name="session", lookup_expr="isnull", help_text="true: only photos and videos that are in no session; false: only those in a session"
    )
    taken_after = django_filters.IsoDateTimeFilter(field_name="taken_at", lookup_expr="gte", help_text="Taken at or after this time")
    taken_before = django_filters.IsoDateTimeFilter(field_name="taken_at", lookup_expr="lt", help_text="Taken before this time")
    updated_after = django_filters.IsoDateTimeFilter(field_name="updated_at", lookup_expr="gt", help_text="Changed after this time (a new upload, a note, a move)")

    session = django_filters.UUIDFilter(
        method="filter_session", help_text="Photos and videos of this session, and those of its archer from the event it is linked to that are in no session"
    )
    not_in_event = django_filters.UUIDFilter(method="filter_not_in_event", help_text="Leave out the photos and videos of this event")

    class Meta:
        model = Media
        fields = ["owner", "event", "kind"]

    def filter_session(self, queryset, name, value):
        session = TrainingSession.objects.filter(pk=resolve_session_id(value) or value).first()
        return queryset.none() if session is None else rows_of_session(queryset, session, "owner")

    def filter_not_in_event(self, queryset, name, value):
        return queryset.exclude(event=value)


class MediaListView(generics.ListAPIView):
    """Photos and videos you may see: your own, those of the archers you coach, those in sessions teammates and friends
    shared, and with `session` those of a session shared with everyone; newest first."""

    serializer_class = MediaSerializer
    filterset_class = MediaFilter

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Media.objects.none()
        # Public sessions of strangers only when asking for one session or one person (their pages).
        params = self.request.query_params
        return readable_media(self.request.user, public="session" in params or "owner" in params)


class MediaDetailView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(responses=MediaSerializer)
    def get(self, request, media_id):
        return Response(MediaSerializer(get_media(request, media_id), context={"request": request}).data)

    @extend_schema(
        request={"multipart/form-data": MediaWriteSerializer},
        parameters=[OpenApiParameter("owner", int, description="Upload for an archer you coach; default: yourself")],
        responses={200: MediaSerializer, 201: MediaSerializer},
    )
    def put(self, request, media_id):
        """Upload the clip with this id, or change its note and session (`session` empty: take it out of its session). Safe to repeat: the files of a clip that exists are not replaced. Moving a clip moves the notes on it with it."""
        existing = Media.objects.filter(pk=media_id).first()
        if existing is not None:
            existing = get_media(request, media_id, write=True)
        owner = existing.owner if existing else request.user
        if existing is None and "owner" in request.query_params:
            try:
                owner = User.objects.filter(pk=int(request.query_params["owner"])).first()
            except ValueError:
                raise ValidationError({"owner": gettext("Give the id of the archer")})
            if owner is None or not can_add_for(request.user, owner):
                raise NotFound()
        serializer = MediaWriteSerializer(existing, data=request.data, context={"owner": owner, "request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if existing is None and data.get("kind") == Media.Kind.VIDEO and not owner.profile.video_allowed:
            raise PermissionDenied(gettext("Video of an archer under 18 needs the consent of the parents first. A coach can record it on the archer's page."))
        if existing is None:
            file, thumbnail = data.pop("file"), data.pop("thumbnail")
            # What the bucket stores as the type: the upload's own header comes from the client, and the type was checked by content.
            file.content_type = "video/mp4" if data.get("kind") == Media.Kind.VIDEO else "image/jpeg"
            thumbnail.content_type = "image/jpeg"
            media = Media(id=media_id, owner=owner, uploaded_by=request.user, size=file.size + thumbnail.size, **data)
            media.file.save("file", file, save=False)  # the name comes from the owner and the id (models.file_path)
            media.thumbnail.save("thumbnail", thumbnail, save=False)
            media.save()
        else:
            media = existing
            moved = "session" in data and data["session"] != media.session
            session = data.pop("session", media.session)
            old_event = media.event
            with transaction.atomic():
                for name, value in data.items():
                    setattr(media, name, value)
                media.save()
                if moved:  # the notes on the clip belong to the session it is in
                    move_to_session(media, session)
                if "event" in data and data["event"] != old_event:
                    # the notes that followed the clip's event follow it again (a note of another team keeps its own)
                    follow = Q(event=old_event) | Q(event__isnull=True) if old_event else Q(event__isnull=True)
                    if media.event is None:
                        media.coach_notes.filter(event=old_event).update(event=None, updated_at=timezone.now())
                    else:
                        media.coach_notes.filter(follow, team=media.event.team).update(event=media.event, updated_at=timezone.now())
        media = visible_media(request.user).get(pk=media.pk)
        return Response(MediaSerializer(media, context={"request": request}).data, status=status.HTTP_200_OK if existing else status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    def delete(self, request, media_id):
        media = get_media(request, media_id, write=True)
        with transaction.atomic():
            forget(Tombstone.Kind.MEDIA, media.pk, [media.owner_id])
            for note in media.coach_notes.all():  # they go with the photo or clip
                forget(Tombstone.Kind.NOTE, note.uid, readers_with_a_copy(note))
            media.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MediaFileView(APIView):
    """The file itself. The <video> and <img> elements cannot send the sign-in header, so the link from the clip
    carries a token (one user, one clip, an hour); the sign-in header works too."""

    permission_classes = [AllowAny]
    part = "file"

    @extend_schema(
        parameters=[OpenApiParameter("token", str, description="From `file_url`; not needed with the sign-in header")],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY, (206, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request, media_id):
        user = request.user if request.user.is_authenticated else None
        if user is None and "token" in request.query_params:
            user_id = read_link(request.query_params["token"], media_id)
            user = User.objects.filter(pk=user_id, is_active=True).first() if user_id else None
        if user is None:
            raise NotFound()  # the same answer as for a clip that is not yours
        media = readable_media(user).filter(pk=media_id).first()
        if media is None:
            raise NotFound()
        if self.part == "thumbnail":
            return serve(request, media.thumbnail, "image/jpeg")
        return serve(request, media.file, "video/mp4" if media.kind == Media.Kind.VIDEO else "image/jpeg")


class MediaThumbnailView(MediaFileView):
    part = "thumbnail"
