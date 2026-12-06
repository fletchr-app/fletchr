import dataclasses
import logging

from django.conf import settings
from django.utils.translation import gettext
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from media.files import serve
from push import apns, fcm
from push.models import Device

from . import access, archer_class, avatar, claims, clubs, email_changes, mail, resets, social
from .proof import fresh_claims
from .serializers import avatar_url
from .models import COACH_ROLES, ClaimCode, ClassOverride, Club, Invite, Role, Team, TeamMember, User, display_name, normalize_code
from .serializers import (
    ArcherNameSerializer,
    ManagedArcherSerializer,
    VideoConsentSerializer,
    ArcherSerializer,
    ClaimCodeSerializer,
    CodePreviewSerializer,
    EmailChangeSerializer,
    EmailConfirmSerializer,
    LinkIdentitySerializer,
    RemoveIdentitySerializer,
    SetPasswordSerializer,
    AppleSignInSerializer,
    GoogleSignInSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    TokenPairSerializer,
    InviteSerializer,
    MemberSerializer,
    MemberClassSerializer,
    ClassOverrideSerializer,
    RosterMemberSerializer,
    MembershipSettingsSerializer,
    MeSerializer,
    RoleChangeSerializer,
    TeamNameSerializer,
    TeamUpdateSerializer,
    ClubHolderSerializer,
    RedeemSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    TeamSerializer,
    details_of,
    set_affiliations,
)

logger = logging.getLogger("core")


def google_web_client_id() -> str:
    """The first of DJANGO_GOOGLE_CLIENT_IDS is the web client (the phone's plugin asks for a token for it as well)."""
    return settings.GOOGLE_CLIENT_IDS[0] if settings.GOOGLE_CLIENT_IDS else ""


@extend_schema(responses=inline_serializer("Health", {"status": serializers.CharField(), "version": serializers.CharField(), "min_app_version": serializers.CharField(), "push": serializers.BooleanField(help_text="Whether the server can send push notifications"), "google_client_id": serializers.CharField(help_text="The Google web client ID for sign-in in the browser; empty when this server offers no Google sign-in"), "apple": serializers.BooleanField(help_text="Whether this server offers Sign in with Apple"), "apns": serializers.BooleanField(help_text="Whether the server can send push notifications to iPhones (`push` is the same for Android)")}))
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response(
        {"status": "ok", "version": settings.SPECTACULAR_SETTINGS["VERSION"], "min_app_version": settings.MIN_APP_VERSION, "push": fcm.available(), "google_client_id": google_web_client_id(), "apple": social.enabled(social.APPLE), "apns": apns.available()}
    )


class RegisterView(APIView):
    """Signup is invite-only: the invite code decides which team and role the new user gets."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite"

    @extend_schema(request=RegisterSerializer, responses={201: RegisterResponseSerializer})
    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if full := access.accounts_full_message():
            raise PermissionDenied(full)
        user = User.objects.create_user(data["email"], data["password"])
        user.profile.name = data["name"]
        user.profile.save()
        try:
            claims.redeem_code(data["invite_code"], user)  # a claim code or an invite
        except ValidationError:
            transaction.set_rollback(True)  # so a bad code doesn't leave an account behind
            raise
        refresh = RefreshToken.for_user(user)
        return Response(
            {"refresh": str(refresh), "access": str(refresh.access_token), "user": MeSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class GoogleSignInView(APIView):
    """Sign in with a Google ID token. With an invite or claim code it registers a new account instead (never without one)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"

    @extend_schema(request=GoogleSignInSerializer, responses={200: RegisterResponseSerializer, 201: RegisterResponseSerializer})
    def post(self, request):
        if not social.enabled(social.GOOGLE):
            raise Http404()  # this server does not offer Google sign-in
        serializer = GoogleSignInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            user, created = social.sign_in(social.GOOGLE, social.verify_google(data["id_token"]), data.get("invite_code", "").strip())
        except social.SocialError as e:
            return Response({"code": e.code, "detail": e.message}, status=e.status)
        refresh = RefreshToken.for_user(user)
        return Response(
            {"refresh": str(refresh), "access": str(refresh.access_token), "user": MeSerializer(user).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AppleSignInView(APIView):
    """Sign in with an Apple identity token. With an invite or claim code it registers a new account instead (never without one)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"

    @extend_schema(request=AppleSignInSerializer, responses={200: RegisterResponseSerializer, 201: RegisterResponseSerializer})
    def post(self, request):
        if not social.enabled(social.APPLE):
            raise Http404()  # this server does not offer Apple sign-in
        serializer = AppleSignInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            claims = social.verify_apple(data["id_token"], data["nonce"])
            # Apple's token carries no name: the one the app got on the first sign-in is only used for a new account.
            claims = dataclasses.replace(claims, name=data.get("name", "").strip())
            user, created = social.sign_in(social.APPLE, claims, data.get("invite_code", "").strip())
        except social.SocialError as e:
            return Response({"code": e.code, "detail": e.message}, status=e.status)
        refresh = RefreshToken.for_user(user)
        return Response(
            {"refresh": str(refresh), "access": str(refresh.access_token), "user": MeSerializer(user).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class RedeemInviteView(APIView):
    """An existing user joins another team."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite"

    @extend_schema(request=RedeemSerializer, responses={201: TeamSerializer})
    def post(self, request):
        serializer = RedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            team = access.redeem_invite(serializer.validated_data["invite_code"], request.user)
        except access.InviteError as e:
            raise ValidationError({"invite_code": str(e)})
        team.my_role = access.role_in(request.user, team)
        team.also_shoots = False
        return Response(TeamSerializer(team, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CodePreviewView(APIView):
    """What a code would do, so the screen can ask for confirmation first. Open to everybody (the code is the secret)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite"

    @extend_schema(request=RedeemSerializer, responses=CodePreviewSerializer)
    def post(self, request):
        serializer = RedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = normalize_code(serializer.validated_data["invite_code"])
        invite = Invite.objects.select_related("team").filter(code=code).first()
        if invite is not None and invite.is_usable:
            return Response({"kind": "invite", "team_name": invite.team.name, "profile_name": None})
        claim = claims.find_claim(code)
        if claim is not None and claim.is_usable:
            return Response({"kind": "claim", "team_name": claim.team.name, "profile_name": claim.profile.profile.name})
        raise ValidationError({"invite_code": gettext("Invalid or expired code")})


class RedeemClaimView(APIView):
    """An archer takes over a profile that a coach kept for them."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite"

    @extend_schema(request=RedeemSerializer, responses={201: TeamSerializer})
    def post(self, request):
        serializer = RedeemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            team = claims.claim_profile(serializer.validated_data["invite_code"], request.user)
        except claims.ClaimError as e:
            raise ValidationError({"invite_code": str(e)})
        team.my_role = access.role_in(request.user, team)
        team.also_shoots = False
        return Response(TeamSerializer(team, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class AvatarUploadSerializer(serializers.Serializer):
    file = serializers.ImageField(help_text="A JPEG of about 256 px, at most 512 KB")


class AvatarResultSerializer(serializers.Serializer):
    avatar_url = serializers.CharField()


class AvatarEditMixin:
    """PUT a new picture or DELETE it, for the profile in `self.profile()`."""

    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "avatar"

    @extend_schema(request={"multipart/form-data": AvatarUploadSerializer}, responses=AvatarResultSerializer)
    def put(self, request, **kwargs):
        profile = self.profile(request, **kwargs)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": gettext("No picture sent")})
        avatar.set_avatar(profile, upload)
        return Response({"avatar_url": avatar_url(request, profile.user_id)})

    @extend_schema(responses={204: None})
    def delete(self, request, **kwargs):
        avatar.remove_avatar(self.profile(request, **kwargs))
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyAvatarView(AvatarEditMixin, APIView):
    def profile(self, request):
        return request.user.profile


class ManagedArcherAvatarView(AvatarEditMixin, APIView):
    """The picture of a profile without an account, set by the coaches of its team."""

    def profile(self, request, team_id, user_id):
        _, user = ManagedArcherDetailView._profile(request, team_id, user_id)
        return user.profile


class AvatarFileView(APIView):
    """The picture itself. The <img> element cannot send the sign-in header, so the link carries a token (one viewer,
    one person, an hour); the sign-in header works too. Every refusal is the same 404."""

    permission_classes = [AllowAny]

    @extend_schema(
        parameters=[OpenApiParameter("token", str, description="From `avatar_url`; not needed with the sign-in header")],
        responses={(200, "image/jpeg"): OpenApiTypes.BINARY},
    )
    def get(self, request, user_id):
        viewer = request.user if request.user.is_authenticated else None
        if viewer is None and "token" in request.query_params:
            viewer_id = avatar.read_link(request.query_params["token"], user_id)
            viewer = User.objects.filter(pk=viewer_id, is_active=True).first() if viewer_id else None
        person = User.objects.select_related("profile").filter(pk=user_id).first()
        if viewer is None or person is None or not access.can_see_avatar(viewer, person):  # checked again: rights change within the hour
            raise NotFound()
        return serve(request, person.profile.avatar, "image/jpeg")


class PasswordNotSet(APIException):
    status_code = 400


def refuse_without_password(user):
    """An account made with Google or Apple has no password to change until it sets one (`SetPasswordView`)."""
    if not user.has_usable_password():
        raise PasswordNotSet({"code": "password_not_set", "detail": gettext("This account signs in with Google or Apple and has no password.")})


MAX_TEAMS_PER_USER = 5  # teams one person may administer


class ChangePasswordView(APIView):
    """Set a new password. Every other session of the account is signed out; this one gets new tokens."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sensitive"

    @extend_schema(request=PasswordChangeSerializer, responses=TokenPairSerializer)
    @transaction.atomic
    def post(self, request):
        refuse_without_password(request.user)
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        Device.objects.filter(user=user).delete()  # the other phones are signed out; this one registers again at once
        mail.send_password_changed(user)
        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class PasswordResetRequestView(APIView):
    """Mail a code to an email address. The answer is the same whether the address has an account or not."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reset_request"

    @extend_schema(request=PasswordResetRequestSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resets.request_reset(serializer.validated_data["email"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(APIView):
    """Set a new password with the code from the mail. All sessions of the account are signed out."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reset_confirm"

    @extend_schema(request=PasswordResetConfirmSerializer, responses={204: None})
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            resets.confirm_reset(**serializer.validated_data)
        except resets.ResetError as e:
            raise ValidationError({e.field: e.messages})
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangeEmailView(APIView):
    """Ask for a new email address (it is the login name). A code goes to the new address; the address changes only with
    `/api/me/email/confirm/` (ADR 0013). Answers 202 with `pending_email` set, or 200 when the address is the current one."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sensitive"

    @extend_schema(request=EmailChangeSerializer, responses={200: MeSerializer, 202: MeSerializer})
    def post(self, request):
        serializer = EmailChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        new_email = serializer.validated_data["new_email"]
        if new_email == user.email.lower():
            user.email_changes.all().delete()
            return Response(MeSerializer(user).data)
        try:
            email_changes.request_change(user, new_email)
        except email_changes.EmailChangeError as e:
            raise ValidationError({e.field: [e.message]})
        return Response(MeSerializer(user).data, status=status.HTTP_202_ACCEPTED)


class ConfirmEmailView(APIView):
    """Type the code mailed to the new address: it becomes the login. A notice goes to the old one."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_confirm"

    @extend_schema(request=EmailConfirmSerializer, responses=MeSerializer)
    def post(self, request):
        serializer = EmailConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            email_changes.confirm_change(request.user, serializer.validated_data["code"])
        except email_changes.EmailChangeError as e:
            raise ValidationError({e.field: [e.message]})
        return Response(MeSerializer(request.user).data)


def social_error(e):
    return Response({"code": e.code, "detail": e.message}, status=e.status)


class IdentityListView(APIView):
    """Link Google or Apple to the signed-in account (ADR 0013): the proof of the account plus a fresh token of the new provider."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sensitive"

    @extend_schema(request=LinkIdentitySerializer, responses=MeSerializer)
    def post(self, request):
        serializer = LinkIdentitySerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        link = serializer.validated_data["link"]
        provider = link["provider"]
        if not social.enabled(provider):
            raise Http404()  # this server does not offer the provider
        claims = fresh_claims(provider, link["id_token"], link.get("nonce", ""))
        if claims is None:
            return social_error(social.SocialError("invalid_token", gettext("%(provider)s sign-in failed. Please try again.") % {"provider": social.PROVIDER_NAMES[provider]}, 401))
        try:
            social.link(request.user, provider, claims)
        except social.SocialError as e:
            return social_error(e)
        mail.send_method_linked(request.user, social.PROVIDER_NAMES[provider])
        return Response(MeSerializer(request.user).data)


class IdentityRemoveView(APIView):
    """Take Google or Apple off the account, unless it is the last way in (`last_method`)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sensitive"

    @extend_schema(request=RemoveIdentitySerializer, responses=MeSerializer)
    def post(self, request, provider):
        if provider not in social.PROVIDER_NAMES:
            raise Http404()
        serializer = RemoveIdentitySerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            social.unlink(request.user, provider)
        except social.SocialError as e:
            return social_error(e)
        mail.send_method_removed(request.user, social.PROVIDER_NAMES[provider])
        return Response(MeSerializer(request.user).data)


class PasswordSetError(APIException):
    status_code = 400


class SetPasswordView(APIView):
    """Give an account made with Google or Apple a password (ADR 0013). The proof is a fresh token of a linked provider; the sessions stay."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "sensitive"

    @extend_schema(request=SetPasswordSerializer, responses=MeSerializer)
    def post(self, request):
        user = request.user
        if user.has_usable_password():
            raise PasswordSetError({"code": "password_set", "detail": gettext("This account has a password already. Change it instead.")})
        serializer = SetPasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        mail.send_password_set(user)
        return Response(MeSerializer(user).data)


class TeamListView(generics.ListAPIView):
    serializer_class = TeamSerializer

    def get_throttles(self):
        # Only creating a team is limited, not reading the list.
        if self.request.method == "POST":
            self.throttle_scope = "team_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @extend_schema(request=TeamNameSerializer, responses={201: TeamSerializer}, methods=["POST"])
    @transaction.atomic
    def post(self, request):
        """Create a team. You become its admin; invite archers and coaches from there."""
        if not access.can_create_teams(request.user):
            raise PermissionDenied(gettext("Creating teams is not open on this server yet. Ask its operator."))
        serializer = TeamNameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if TeamMember.objects.filter(user=request.user, role=Role.ADMIN).count() >= MAX_TEAMS_PER_USER:
            raise ValidationError(gettext("You already manage %(n)s teams") % {"n": MAX_TEAMS_PER_USER})
        team = Team.objects.create(name=serializer.validated_data["name"])
        TeamMember.objects.create(team=team, user=request.user, role=Role.ADMIN)
        team.my_role = Role.ADMIN
        team.also_shoots = False
        return Response(TeamSerializer(team, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Team.objects.none()
        mine = TeamMember.objects.filter(team=OuterRef("pk"), user=self.request.user)
        return (
            access.teams_of(self.request.user)
            .annotate(my_role=Subquery(mine.values("role")[:1]), also_shoots=Subquery(mine.values("also_shoots")[:1]))
            .select_related("club")
            .order_by("name")
        )


def get_my_team(request, team_id):
    """404 for teams the user isn't in, so team ids can't be probed."""
    return get_object_or_404(access.teams_of(request.user), pk=team_id)


class TeamDetailView(APIView):
    @staticmethod
    def _team(request, team_id):
        mine = TeamMember.objects.filter(team=OuterRef("pk"), user=request.user)
        return get_object_or_404(
            access.teams_of(request.user)
            .annotate(my_role=Subquery(mine.values("role")[:1]), also_shoots=Subquery(mine.values("also_shoots")[:1]))
            .select_related("club"),
            pk=team_id,
        )

    @extend_schema(responses=TeamSerializer)
    def get(self, request, team_id):
        return Response(TeamSerializer(self._team(request, team_id), context={"request": request}).data)

    @extend_schema(responses={204: None})
    @transaction.atomic
    def delete(self, request, team_id):
        """
        Delete the team for good. Only admins. Goes with it: memberships, invites, claim codes, the notes
        written in the team, and the profiles of archers without an account. Real accounts and their
        sessions and equipment stay.
        """
        team = self._team(request, team_id)
        if team.my_role != Role.ADMIN:
            raise PermissionDenied(gettext("Only team admins can delete the team"))
        claims.delete_team(Team.objects.get(pk=team.pk))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=TeamUpdateSerializer, responses=TeamSerializer)
    @transaction.atomic
    def patch(self, request, team_id):
        """Rename the team, switch the ranking of archers on or off, or set its club. Only admins. The first club gives
        every archer a row with it; a change moves the rows of the archers in `move` (see `club-holders/`), who are
        notified; taking the club away changes no row."""
        team = self._team(request, team_id)
        if team.my_role != Role.ADMIN:
            raise PermissionDenied(gettext("Only team admins can change the team"))
        serializer = TeamUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        changes = dict(serializer.validated_data)
        move = changes.pop("move", [])
        if "club_id" in changes:
            club_id = changes.pop("club_id")
            if club_id is not None and not clubs.may_choose(request.user, club_id, keep={team.club_id}):
                raise ValidationError({"club_id": [gettext("Unknown club")]})
            clubs.change_team_club(team, Club.objects.filter(pk=club_id).first() if club_id is not None else None, move)
        for field, value in changes.items():
            setattr(team, field, value)
        if changes:
            team.save(update_fields=list(changes))
        return Response(TeamSerializer(team, context={"request": request}).data)


class ClubHoldersView(APIView):
    @extend_schema(responses=ClubHolderSerializer(many=True))
    def get(self, request, team_id):
        """The archers whose row would move with a change of the team's club: those with a row with the current club,
        except archers in another team that still has it. Only admins."""
        team = get_my_team(request, team_id)
        if not access.is_admin_in(request.user, team):
            raise PermissionDenied(gettext("Only team admins can change the team"))
        found = sorted(clubs.holders(team, team.club), key=lambda m: (display_name(m.user).lower(), m.user_id))
        return Response(ClubHolderSerializer(found, many=True).data)


class MemberListView(generics.ListAPIView):
    serializer_class = MemberSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TeamMember.objects.none()
        team = get_my_team(self.request, self.kwargs["team_id"])
        return access.members_visible_to(self.request.user, team).prefetch_related("user__affiliations__club").order_by("user__profile__name", "user__email")


class RosterView(generics.ListAPIView):
    """The members of a team as the other members see them: name, role and picture, no email. Left out: profiles
    without an account, and everybody whose `visibility` does not reach the viewer (themselves are always in it).
    Coaches and admins have the full list, with addresses, in `members/`."""

    serializer_class = RosterMemberSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TeamMember.objects.none()
        team = get_my_team(self.request, self.kwargs["team_id"])
        relations = access.relations_of(self.request.user)
        members = TeamMember.objects.filter(team=team, user__is_managed=False).select_related("user__profile")
        order = {Role.ADMIN: 0, Role.COACH: 1, Role.ARCHER: 2}
        shown = [m for m in members if access.sees_person(relations.get(m.user_id), m.user.profile)]
        return sorted(shown, key=lambda m: (order[m.role], m.user.profile.name.lower(), m.user_id))


class MemberDetailView(APIView):
    @extend_schema(request=RoleChangeSerializer, responses=MemberSerializer)
    def patch(self, request, team_id, user_id):
        """Change someone's role. Only admins; a team always keeps at least one admin."""
        team = get_my_team(request, team_id)
        if not access.is_admin_in(request.user, team):
            raise PermissionDenied(gettext("Only team admins can change roles"))
        member = get_object_or_404(TeamMember.objects.select_related("user__profile"), team=team, user_id=user_id)
        serializer = RoleChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data["role"]
        if member.role == Role.ADMIN and role != Role.ADMIN and not TeamMember.objects.filter(team=team, role=Role.ADMIN).exclude(pk=member.pk).exists():
            raise ValidationError(gettext("A team needs at least one admin"))
        member.role = role
        if role == Role.ARCHER:
            member.also_shoots = False  # an archer's sessions are visible to the coaches anyway
        member.save(update_fields=["role", "also_shoots"])
        return Response(MemberSerializer(member, context={"request": request}).data)

    @extend_schema(responses={204: None})
    def delete(self, request, team_id, user_id):
        team = get_my_team(request, team_id)
        if not access.is_admin_in(request.user, team):
            raise PermissionDenied(gettext("Only team admins can remove members"))
        member = get_object_or_404(TeamMember.objects.select_related("user"), team=team, user_id=user_id)
        if member.user.is_managed:
            # Without its team nobody could see the profile or its sessions any more, and nothing would delete them.
            return Response(
                {"detail": gettext("An archer without an account is not removed but deleted, with their sessions")},
                status=status.HTTP_409_CONFLICT,
            )
        if member.role == Role.ADMIN and not TeamMember.objects.filter(team=team, role=Role.ADMIN).exclude(pk=member.pk).exists():
            raise ValidationError(gettext("A team needs at least one admin"))
        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberClassView(APIView):
    """The class of a team member for the current season (#230). The coaches of the team set another one for this
    season, also for an archer with an account (the declaration goes through the club); it ends with the season."""

    def _member(self, request, team_id, user_id):
        team = get_my_team(request, team_id)
        if not access.is_coach_in(request.user, team):
            raise PermissionDenied(gettext("Only coaches can change the class"))
        member = get_object_or_404(TeamMember.objects.select_related("user__profile"), team=team, user_id=user_id)
        return member.user

    def _answer(self, user):
        table = archer_class.table_for(a.association for a in user.affiliations.all())
        return Response(
            MemberClassSerializer(
                {"archer_class": archer_class.current(user), "classes": [{"key": c["key"], "name": c["name"]} for c in table["classes"]]}
            ).data
        )

    @extend_schema(responses=MemberClassSerializer)
    def get(self, request, team_id, user_id):
        return self._answer(self._member(request, team_id, user_id))

    @extend_schema(request=ClassOverrideSerializer, responses=MemberClassSerializer)
    def put(self, request, team_id, user_id):
        user = self._member(request, team_id, user_id)
        serializer = ClassOverrideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        table = archer_class.table_for(a.association for a in user.affiliations.all())
        key = serializer.validated_data["class_key"]
        if archer_class.find(table, key) is None:
            raise ValidationError({"class_key": gettext("Unknown class")})
        season = archer_class.season_of(table, timezone.localdate())
        if not archer_class.is_valid_for(table, season):
            raise ValidationError(gettext("The classes of this season are not known yet"))
        ClassOverride.objects.update_or_create(
            user=user, table=table["key"], season=season, defaults={"class_key": key, "set_by": request.user, "set_at": timezone.now()}
        )
        logger.info("User %s set class %s %s %s for %s", request.user.pk, table["key"], season, key, user.pk)
        return self._answer(user)

    @extend_schema(responses=MemberClassSerializer)
    def delete(self, request, team_id, user_id):
        """Back to the calculated class for this season."""
        user = self._member(request, team_id, user_id)
        table = archer_class.table_for(a.association for a in user.affiliations.all())
        ClassOverride.objects.filter(user=user, table=table["key"], season=archer_class.season_of(table, timezone.localdate())).delete()
        return self._answer(user)


class InviteListCreateView(generics.ListCreateAPIView):
    serializer_class = InviteSerializer

    def get_team(self):
        team = get_my_team(self.request, self.kwargs["team_id"])
        if not access.is_admin_in(self.request.user, team):
            raise PermissionDenied(gettext("Only team admins can manage invites"))
        return team

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Invite.objects.none()
        return Invite.objects.filter(team=self.get_team(), used_at__isnull=True, expires_at__gt=timezone.now()).order_by("-created_at")

    def perform_create(self, serializer):
        team = self.get_team()
        if full := access.team_full_message(team):
            raise ValidationError(full)  # an invite nobody could use
        serializer.save(team=team, created_by=self.request.user)


class InviteDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, team_id, pk):
        team = get_my_team(request, team_id)
        if not access.is_admin_in(request.user, team):
            raise PermissionDenied(gettext("Only team admins can manage invites"))
        get_object_or_404(Invite, team=team, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def coached_team(request, team_id):
    team = get_my_team(request, team_id)
    if not access.is_coach_in(request.user, team):
        raise PermissionDenied(gettext("Only coaches can manage the archers of a team"))
    return team


class ManagedArcherListView(APIView):
    @extend_schema(request=ArcherNameSerializer, responses={201: MemberSerializer})
    @transaction.atomic
    def post(self, request, team_id):
        """Add an archer without an account: a profile that only the coaches of the team can see."""
        team = coached_team(request, team_id)
        serializer = ArcherNameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if full := access.team_full_message(team):
            raise ValidationError(full)
        user = User.objects.create_managed(serializer.validated_data["name"])
        member = TeamMember.objects.create(team=team, user=user, role=Role.ARCHER)
        clubs.joined(team, user, Role.ARCHER)
        return Response(MemberSerializer(member, context={"request": request}).data, status=status.HTTP_201_CREATED)


class ManagedArcherDetailView(APIView):
    @staticmethod
    def _profile(request, team_id, user_id):
        team = coached_team(request, team_id)
        profile = claims.managed_archer(request.user, team, user_id)
        if profile is None:
            raise NotFound()
        return team, profile

    @extend_schema(request=ManagedArcherSerializer, responses=MemberSerializer)
    def patch(self, request, team_id, user_id):
        """Rename the profile, or set its dominant hand and eye, date of birth and details for competitions."""
        team, profile = self._profile(request, team_id, user_id)
        serializer = ManagedArcherSerializer(data=request.data, context={"request": request, "archer": profile})
        serializer.is_valid(raise_exception=True)
        changes = dict(serializer.validated_data)
        rows = changes.pop("affiliations", None)
        with transaction.atomic():
            for field, value in changes.items():
                setattr(profile.profile, field, value)
            if changes:
                profile.profile.save(update_fields=list(changes))
            if rows is not None:
                set_affiliations(profile, rows)
        return Response(MemberSerializer(TeamMember.objects.get(team=team, user=profile), context={"request": request}).data)

    @extend_schema(responses={204: None})
    def delete(self, request, team_id, user_id):
        """Remove the profile with its sessions and the notes about it, for good."""
        _, profile = self._profile(request, team_id, user_id)
        profile.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClaimCodeView(APIView):
    @extend_schema(request=None, responses={201: ClaimCodeSerializer})
    @transaction.atomic
    def post(self, request, team_id, user_id):
        """A new code for the archer to take over this profile. An earlier code stops working."""
        team, profile = ManagedArcherDetailView._profile(request, team_id, user_id)
        profile.claim_codes.all().delete()
        claim = ClaimCode.objects.create(profile=profile, team=team, created_by=request.user)
        return Response(ClaimCodeSerializer(claim).data, status=status.HTTP_201_CREATED)


def consent_data(profile) -> dict:
    by = profile.video_consent_by
    return {
        "video_allowed": profile.video_allowed,
        "video_consent_at": profile.video_consent_at,
        "video_consent_by": display_name(by) if by else None,
    }


class ArcherView(APIView):
    @extend_schema(responses=ArcherSerializer)
    def get(self, request, user_id):
        """Who this is, for an archer whose training I may see."""
        archer = get_object_or_404(access.archers_visible_to(request.user).select_related("profile"), pk=user_id)
        coached = TeamMember.objects.filter(user=request.user, role__in=COACH_ROLES).values("team")
        team = Team.objects.filter(pk__in=coached, memberships__user=archer).order_by("name").first()
        return Response(
            {
                "id": archer.pk,
                "name": archer.profile.name or ("" if archer.is_managed else archer.email),
                "managed": archer.is_managed,
                "team_id": team and team.pk,
                "team_name": team and team.name,
                "dominant_hand": archer.profile.dominant_hand,
                "dominant_eye": archer.profile.dominant_eye,
                "age": archer.profile.age,
                # Coaches see the age; the date itself only where they keep the profile themselves.
                "date_of_birth": archer.profile.date_of_birth if archer.is_managed else None,
                **consent_data(archer.profile),
                "avatar_allowed": archer.profile.avatar_allowed,
                "avatar_url": avatar_url(request, archer.pk) if access.can_see_avatar(request.user, archer) else "",
                # Only the archer and the coaches of their teams; a friend who sees the training does not.
                "details": details_of(archer, {"request": request}) if team is not None or archer.pk == request.user.pk else None,
            }
        )


class VideoConsentView(APIView):
    """A coach records that the parents of an archer under 18 consented to video, or withdraws that. Without it no video of the archer is added."""

    def _archer(self, request, user_id):
        archer = get_object_or_404(access.archers_visible_to(request.user).exclude(pk=request.user.pk).select_related("profile"), pk=user_id)
        return archer

    @extend_schema(request=None, responses=VideoConsentSerializer)
    def put(self, request, user_id):
        archer = self._archer(request, user_id)
        archer.profile.video_consent_at = timezone.now()
        archer.profile.video_consent_by = request.user
        archer.profile.save(update_fields=["video_consent_at", "video_consent_by"])
        logger.info("User %s recorded video consent for %s", request.user.pk, archer.pk)
        return Response(consent_data(archer.profile))

    @extend_schema(responses=VideoConsentSerializer)
    def delete(self, request, user_id):
        """Withdrawn: new video is refused again. Clips that exist stay until someone deletes them."""
        archer = self._archer(request, user_id)
        archer.profile.video_consent_at = None
        archer.profile.video_consent_by = None
        archer.profile.save(update_fields=["video_consent_at", "video_consent_by"])
        logger.info("User %s withdrew video consent for %s", request.user.pk, archer.pk)
        return Response(consent_data(archer.profile))


class MyMembershipView(APIView):
    """My own settings in a team. Only I can change them."""

    @extend_schema(request=MembershipSettingsSerializer, responses=MembershipSettingsSerializer)
    def patch(self, request, team_id):
        team = get_my_team(request, team_id)
        membership = TeamMember.objects.get(team=team, user=request.user)
        if membership.role not in COACH_ROLES:
            raise PermissionDenied(gettext("Only coaches can choose this: archers' sessions are always visible to their coaches"))
        serializer = MembershipSettingsSerializer(membership, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request, team_id):
        """Leave the team. Your sessions and equipment stay yours; a team keeps at least one admin."""
        team = get_my_team(request, team_id)
        membership = TeamMember.objects.get(team=team, user=request.user)
        if membership.role == Role.ADMIN and not TeamMember.objects.filter(team=team, role=Role.ADMIN).exclude(pk=membership.pk).exists():
            raise ValidationError(gettext("You are the only admin. Make someone else an admin first, or delete the team."))
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SafeTokenRefreshView(TokenRefreshView):
    """simplejwt crashes (500) when the account behind a refresh token has been deleted: refuse it (401) instead."""

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except User.DoesNotExist:
            raise InvalidToken(gettext("This account no longer exists"))
