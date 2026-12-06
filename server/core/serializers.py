from datetime import date

from django.utils.translation import gettext
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from badges.serializers import HeldBadgeSerializer, held_by
from equipment.models import BowFields

from .friends import is_minor
from . import access, archer_class, associations, audience, clubs, social
from .email_changes import CHANGE_LIFETIME
from .proof import PasswordProofMixin
from .avatar import sign_link
from .models import COACH_ROLES, MAX_AFFILIATIONS, Affiliation, ClaimCode, Club, Invite, Profile, Role, Team, TeamMember, User, display_name


def check_birth_date(value):
    if value is not None and (value > timezone.localdate() or value.year < 1900):
        raise serializers.ValidationError(gettext("Enter a date of birth in the past"))
    return value


class ClubSerializer(serializers.ModelSerializer):
    mine = serializers.SerializerMethodField(help_text="You made it; with `confirmed` false only you and your teammates find it")
    associations = serializers.ListField(child=serializers.CharField(), read_only=True, help_text="Keys from shared/associations.json; may be empty")

    class Meta:
        model = Club
        fields = ["id", "name", "country", "town", "associations", "confirmed", "mine"]
        read_only_fields = fields

    def get_mine(self, club) -> bool:
        request = self.context.get("request")
        return request is not None and club.created_by_id is not None and club.created_by_id == request.user.pk


class ClubCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    country = serializers.CharField(max_length=2, help_text="ISO 3166 code, from shared/countries.json")
    town = serializers.CharField(max_length=100)
    associations = serializers.ListField(child=serializers.CharField(), required=False, default=list, help_text="Keys from shared/associations.json, may be empty")
    force = serializers.BooleanField(required=False, default=False, help_text="Make it although similar names exist (never when the same club is in the list)")

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError(gettext("A club needs a name"))
        return value

    def validate_town(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError(gettext("Enter the town of the club"))
        return value

    def validate_country(self, value):
        value = value.upper()
        if value not in clubs.countries():
            raise serializers.ValidationError(gettext("Unknown country"))
        return value

    def validate_associations(self, value):
        if any(not associations.is_known(k) for k in value):
            raise serializers.ValidationError(gettext("Unknown association"))
        return list(dict.fromkeys(value))


class ClubCreateResultSerializer(serializers.Serializer):
    club = ClubSerializer(allow_null=True, help_text="The new club; null when similar names came back first")
    similar = ClubSerializer(many=True, help_text='Clubs with the same or a close name in that country: ask "Did you mean ...?"')
    exists = serializers.BooleanField(help_text="The same club (name and town) is in the list: `similar` holds it, `force` does not help")


class AffiliationSerializer(serializers.ModelSerializer):
    association = serializers.CharField(max_length=20, allow_blank=True, required=False, default="", help_text="Key from shared/associations.json; empty only with a club")
    club = ClubSerializer(read_only=True, allow_null=True)
    club_id = serializers.IntegerField(write_only=True, required=False, allow_null=True, default=None, help_text="The club (from /api/clubs/), null for none")

    class Meta:
        model = Affiliation
        fields = ["association", "club", "club_id", "licence_number"]
        extra_kwargs = {"licence_number": {"help_text": "Free text, as on the pass of the association"}}

    def validate_association(self, value):
        if value and not associations.is_known(value):
            raise serializers.ValidationError(gettext("Unknown association"))
        return value

    def validate_licence_number(self, value):
        return value.strip()

    def validate(self, attrs):
        if not attrs.get("association") and attrs.get("club_id") is None:
            raise serializers.ValidationError(gettext("Choose an association or a club"))
        return attrs


def check_affiliations(rows, writer, owner):
    """The rows as a whole: at most MAX_AFFILIATIONS, no association and club twice, and only clubs the writer finds in
    the search or clubs the owner's rows have already (somebody else chose them before)."""
    if len(rows) > MAX_AFFILIATIONS:
        raise serializers.ValidationError(gettext("At most %(n)s associations") % {"n": MAX_AFFILIATIONS})
    keys = [(r.get("association", ""), r.get("club_id")) for r in rows]
    if len(set(keys)) != len(keys):
        raise serializers.ValidationError(gettext("The same association and club are listed twice"))
    chosen = {r["club_id"] for r in rows if r.get("club_id") is not None}
    if chosen:
        keep = set(owner.affiliations.exclude(club=None).values_list("club_id", flat=True)) if owner is not None else set()
        allowed = keep | set(clubs.visible_to(writer).filter(pk__in=chosen - keep).values_list("pk", flat=True))
        if chosen - allowed:
            raise serializers.ValidationError(gettext("Unknown club"))
    return rows


def check_bow_types(value):
    if not isinstance(value, list) or any(t not in BowFields.Type.values for t in value):
        raise serializers.ValidationError(gettext("Unknown bow type"))
    if len(set(value)) != len(value):
        raise serializers.ValidationError(gettext("A bow type is listed twice"))
    return value


def set_affiliations(user, rows):
    """Replace the person's memberships with `rows`, in this order."""
    user.affiliations.all().delete()
    Affiliation.objects.bulk_create(
        Affiliation(user=user, position=i, association=row.get("association", ""), club_id=row.get("club_id"), licence_number=row.get("licence_number", ""))
        for i, row in enumerate(rows)
    )


DETAIL_FIELDS = ["affiliations", "bow_types", "gender", "draw_length"]


class ClassBowSerializer(serializers.Serializer):
    bow_type = serializers.ChoiceField(choices=BowFields.Type.choices)
    number = serializers.IntegerField(allow_null=True, help_text="The class number for this bow type (DSB); null for WA, longbow, traditional and without a gender")


class ArcherClassSerializer(serializers.Serializer):
    """The archer's class in the current season (#230), calculated or set by a coach for this season."""

    table = serializers.ChoiceField(choices=["dsb", "wa"], help_text="DSB for an archer with a DSB association, else World Archery")
    season = serializers.IntegerField(help_text="The year the season is named after; the DSB sport year 2027 starts on 01.10.2026")
    key = serializers.CharField(help_text="Key of the class in the table")
    name = serializers.CharField(help_text="As the association writes it (German for DSB), with the gender if it is known")
    bows = ClassBowSerializer(many=True, help_text="One per bow type the archer competes with")
    suggested_key = serializers.CharField(allow_null=True, help_text="The class calculated from the date of birth; null without one")
    overridden = serializers.BooleanField(help_text="A coach set the class for this season")
    set_by = serializers.CharField(allow_null=True, help_text="Name of the coach who set it, null if not set or the coach's account is gone")
    set_at = serializers.DateTimeField(allow_null=True)


class ClassOverrideSerializer(serializers.Serializer):
    class_key = serializers.CharField(max_length=20, help_text="Key of a class of the archer's table (`classes` of GET .../class/)")


class ClassChoiceSerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField(help_text="Without the gender")


class MemberClassSerializer(serializers.Serializer):
    """What a coach needs to change an archer's class: the class now and the classes of the table to choose from."""

    archer_class = ArcherClassSerializer(allow_null=True)
    classes = ClassChoiceSerializer(many=True, help_text="Youngest first")


class DetailsSerializer(serializers.Serializer):
    """The details as they are read by somebody else (members list, archer screen); empty for who may not see them."""

    affiliations = AffiliationSerializer(many=True, help_text="Memberships of associations, the first is the one to show")
    bow_types = serializers.ListField(child=serializers.ChoiceField(choices=BowFields.Type.choices), help_text="Bow types competed with")
    gender = serializers.ChoiceField(choices=Profile.Gender.choices, allow_blank=True, help_text="Empty: not given")
    draw_length = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True, help_text="The archer's draw length in inches")
    archer_class = ArcherClassSerializer(allow_null=True, help_text="Null without a date of birth and without a class set by a coach")


def details_of(user, context=None) -> dict:
    """The competition details (#228) of a person, for themselves and the coaches of their teams, as DetailsSerializer writes them."""
    profile = user.profile
    return DetailsSerializer({
        "affiliations": list(user.affiliations.all()),
        "bow_types": profile.bow_types,
        "gender": profile.gender,
        "draw_length": profile.draw_length,
        "archer_class": archer_class.current(user),
    }, context=context or {}).data


def clubs_of(user, context=None) -> list:
    """The clubs of a person in the order of their rows, once each: for whoever sees their name (#229)."""
    seen, found = set(), []
    for row in user.affiliations.all():
        if row.club_id is not None and row.club_id not in seen:
            seen.add(row.club_id)
            found.append(row.club)
    return ClubSerializer(found, many=True, context=context or {}).data


def avatar_url(request, person_id) -> str:
    return request.build_absolute_uri(f"/api/users/{person_id}/avatar/?token={sign_link(person_id, request.user.pk)}")


class ProfileSerializer(serializers.ModelSerializer):
    video_allowed = serializers.BooleanField(read_only=True, help_text="False for an archer under 18 whose parents' consent is not on record")
    avatar_allowed = serializers.BooleanField(read_only=True, help_text="False for an archer under 18 whose parents' consent is not on record")
    avatar_url = serializers.SerializerMethodField(help_text="Empty without a picture; opens for an hour, fetch again for a new link")
    archer_class = serializers.SerializerMethodField(help_text="My class in the current season (#230); null without a date of birth and without a class a coach set")
    media_used_bytes = serializers.IntegerField(read_only=True, help_text="Photos and videos this person uploaded (the file and its preview)")
    media_quota_bytes = serializers.IntegerField(read_only=True, help_text="How much they may upload; new uploads are refused above it")
    affiliations = AffiliationSerializer(
        many=True, required=False, source="user.affiliations", help_text="My memberships of associations, the first is the one to show; written as a whole list"
    )
    bow_types = serializers.ListField(
        child=serializers.CharField(), required=False, help_text="Bow types I compete with (recurve, compound, barebow, longbow, traditional)"
    )

    class Meta:
        model = Profile
        fields = ["name", "dominant_hand", "dominant_eye", "date_of_birth", "units", "training_visibility", "visibility", "equipment_visibility", "push_notes", "push_evaluations", "push_team", "push_thumbs", "push_comments", "push_friends", "push_badges", "push_homework", "video_allowed", "avatar_allowed", "avatar_url", "media_used_bytes", "media_quota_bytes", *DETAIL_FIELDS, "archer_class"]
        extra_kwargs = {
            "gender": {"help_text": "`male`, `female`, empty: not given. Only I and the coaches of my teams see it, as all the details for competitions"},
            "draw_length": {"help_text": "My draw length in inches"},
            "training_visibility": {"help_text": "Who sees a new session unless the session says otherwise, on the scale `me` to `everyone`"},
            "equipment_visibility": {"help_text": "Who sees my bows and arrows and the equipment on my shared sessions, on the scale `me` to `everyone`; coaches always"},
            "visibility": {"help_text": "Who sees my name and picture in the team: `team`, `coaches` or `me`. `everyone` is refused for now"},
            "push_notes": {"help_text": "Notify me when a coach shares a note with me"},
            "push_evaluations": {"help_text": "Notify me when a coach shares an evaluation with me"},
            "push_team": {"help_text": "Notify me when somebody uses an invite or claim code I made, or my team moves my membership to its new club"},
            "push_thumbs": {"help_text": "Notify me when somebody gives one of my sessions a thumbs up"},
            "push_comments": {"help_text": "Notify me when somebody comments on one of my sessions"},
            "push_friends": {"help_text": "Notify me when somebody sends me a friend request or accepts mine"},
            "push_badges": {"help_text": "Notify me when a coach awards me a badge"},
            "push_homework": {"help_text": "Notify me when a coach gives me homework"},
        }

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("Enter your name"))
        return value

    def validate_training_visibility(self, value):
        user = self.context["request"].user
        return access.check_visibility(value, user, user)

    def validate_equipment_visibility(self, value):
        user = self.context["request"].user
        return access.check_visibility(value, user, user)

    def validate_visibility(self, value):
        if value not in audience.PROFILE_ACCEPTED:
            raise serializers.ValidationError(gettext("Not available yet"))
        if audience.wider(value, audience.MINOR_PROFILE_MAX) and is_minor(self.context["request"].user):
            raise serializers.ValidationError(gettext("Archers under 18 cannot be found by people outside their teams"))
        return value

    @extend_schema_field(ArcherClassSerializer(allow_null=True))
    def get_archer_class(self, profile):
        found = archer_class.current(profile.user)
        return found and ArcherClassSerializer(found).data

    def get_avatar_url(self, profile) -> str:
        request = self.context.get("request")
        if request is None or not profile.avatar or not profile.avatar_allowed:
            return ""
        return avatar_url(request, profile.user_id)

    def validate_date_of_birth(self, value):
        return check_birth_date(value)

    def validate_affiliations(self, value):
        user = self.context["request"].user
        return check_affiliations(value, user, user)

    def validate_bow_types(self, value):
        return check_bow_types(value)


class MeSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer()
    has_password = serializers.SerializerMethodField(help_text="False for an account made with Google or Apple until it sets one (POST /api/me/password/set/)")
    sign_in_providers = serializers.SerializerMethodField(help_text="Providers (google, apple) that can sign in to this account")
    pending_email = serializers.SerializerMethodField(help_text="A new address waiting for the code mailed to it, or null")
    can_create_teams = serializers.SerializerMethodField(help_text="Whether this account may create a team on this server")

    class Meta:
        model = User
        fields = ["id", "email", "profile", "has_password", "sign_in_providers", "pending_email", "can_create_teams"]
        read_only_fields = ["id", "email"]

    def get_has_password(self, user) -> bool:
        return user.has_usable_password()

    def get_sign_in_providers(self, user) -> list[str]:
        return sorted(user.social_identities.values_list("provider", flat=True))

    def get_pending_email(self, user) -> str | None:
        change = user.email_changes.filter(created_at__gt=timezone.now() - CHANGE_LIFETIME).order_by("-created_at").first()
        return change.new_email if change else None

    def get_can_create_teams(self, user) -> bool:
        return access.can_create_teams(user)

    @transaction.atomic
    def update(self, instance, validated_data):
        profile = validated_data.pop("profile", {})
        rows = profile.pop("user", {}).get("affiliations")  # the source is `user.affiliations`
        for field, value in profile.items():
            setattr(instance.profile, field, value)
            if field in ("training_visibility", "equipment_visibility"):
                setattr(instance.profile, f"{field}_chosen", True)  # kept when a date of birth under 18 comes later
        instance.profile.save()
        if rows is not None:
            set_affiliations(instance, rows)
        return instance


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    name = serializers.CharField(max_length=150)
    invite_code = serializers.CharField()

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(gettext("An account with this email already exists"))
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs


class RegisterResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = MeSerializer()


class RedeemSerializer(serializers.Serializer):
    invite_code = serializers.CharField()


class TeamSerializer(serializers.ModelSerializer):
    my_role = serializers.CharField(read_only=True)
    also_shoots = serializers.BooleanField(read_only=True, help_text="Whether I share my own training with the other coaches")
    club = ClubSerializer(read_only=True, allow_null=True, help_text="The club the team belongs to; its archers get a membership row with it")

    class Meta:
        model = Team
        fields = ["id", "name", "show_ranking", "club", "my_role", "also_shoots"]


class TeamNameSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("A team needs a name"))
        return value


class TeamUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    show_ranking = serializers.BooleanField(required=False, help_text="Whether coaches see the table that compares the archers")
    club_id = serializers.IntegerField(
        required=False, allow_null=True, help_text="The team's club (from /api/clubs/), null for none. The first club gives every archer a row with it"
    )
    move = serializers.ListField(
        child=serializers.IntegerField(), required=False, default=list,
        help_text="With a new club_id: the archers (user ids from club-holders/) whose row moves from the old club to the new one",
    )

    def validate_name(self, value):
        return TeamNameSerializer().validate_name(value)

    def validate(self, attrs):
        if not {"name", "show_ranking", "club_id"} & attrs.keys():
            raise serializers.ValidationError(gettext("Give a name, show_ranking or club_id"))
        return attrs


class ClubHolderSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="user_id")
    name = serializers.SerializerMethodField()

    def get_name(self, member) -> str:
        return display_name(member.user)


class RoleChangeSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices)


class MembershipSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamMember
        fields = ["also_shoots"]


class MemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    name = serializers.CharField(source="user.profile.name", read_only=True)
    email = serializers.SerializerMethodField(help_text="Empty for an archer without an account, and for a viewer who is an archer (only coaches and admins see addresses)")
    managed = serializers.BooleanField(source="user.is_managed", read_only=True, help_text="A profile kept by a coach, without an account")

    avatar_url = serializers.SerializerMethodField(help_text="Empty if there is no picture or the viewer may not see it; opens for an hour")
    badges = serializers.SerializerMethodField(help_text="Badges their coaches awarded them, oldest first")
    date_of_birth = serializers.SerializerMethodField(help_text="Only for an archer without an account (the coaches keep it), else null")
    dominant_hand = serializers.SerializerMethodField(help_text="Only for an archer without an account, else empty")
    dominant_eye = serializers.SerializerMethodField(help_text="Only for an archer without an account, else empty")
    details = serializers.SerializerMethodField(help_text="Details for competitions; only for the person themselves and the coaches of the team, else null")

    class Meta:
        model = TeamMember
        fields = [
            "user_id",
            "name",
            "email",
            "managed",
            "role",
            "also_shoots",
            "joined_at",
            "avatar_url",
            "badges",
            "date_of_birth",
            "dominant_hand",
            "dominant_eye",
            "details",
        ]

    # A profile without an account is seen by the coaches of its team only (members_visible_to), who keep these details.
    # Of anybody else they are private and stay out.
    def get_date_of_birth(self, member) -> date | None:
        return member.user.profile.date_of_birth if member.user.is_managed else None

    def get_dominant_hand(self, member) -> str:
        return member.user.profile.dominant_hand if member.user.is_managed else ""

    def get_dominant_eye(self, member) -> str:
        return member.user.profile.dominant_eye if member.user.is_managed else ""

    @extend_schema_field(DetailsSerializer(allow_null=True))
    def get_details(self, member):
        # Archers see the coaches of their team in this list (members_visible_to): the gate is the viewer's role, not the row.
        request = self.context.get("request")
        if request is None or not (member.user_id == request.user.pk or self._viewer_role(member.team_id) in COACH_ROLES):
            return None
        return details_of(member.user, self.context)

    def _viewer_role(self, team_id):
        roles = self.context.setdefault("_viewer_roles", {})
        if team_id not in roles:
            roles[team_id] = access.role_in(self.context["request"].user, team_id)
        return roles[team_id]

    def _relations(self):
        request = self.context["request"]
        return self.context.setdefault("_relations", access.relations_of(request.user))

    def get_avatar_url(self, member) -> str:
        """The rule of access.can_see_avatar (`sees_person`), with the viewer's relations read once per request."""
        request = self.context.get("request")
        profile = member.user.profile
        if request is None or not profile.avatar or not profile.avatar_allowed:
            return ""
        if not access.sees_person(self._relations().get(member.user_id), profile, member.user.is_managed):
            return ""
        return avatar_url(request, member.user_id)

    @extend_schema_field(HeldBadgeSerializer(many=True))
    def get_badges(self, member):
        """Read once for the whole list: the members shown are the ones whose name the viewer sees."""
        if "_badges" not in self.context:
            listed = self.parent.instance if isinstance(self.parent, serializers.ListSerializer) else [member]
            self.context["_badges"] = held_by(m.user_id for m in listed)
        return self.context["_badges"].get(member.user_id, [])

    def get_email(self, obj) -> str:
        """Only for the viewer themselves and for the coaches and admins of the team: archers see no addresses."""
        request = self.context.get("request")
        if obj.user.is_managed or request is None:
            return ""
        if obj.user_id == request.user.pk or self._viewer_role(obj.team_id) in COACH_ROLES:
            return obj.user.email
        return ""


class RosterMemberSerializer(MemberSerializer):
    """What a team member sees of another: name, role and picture. No email."""

    name = serializers.SerializerMethodField(help_text="Empty if the person has not set a name; the app shows a placeholder")

    class Meta:
        model = TeamMember
        fields = ["user_id", "name", "role", "avatar_url", "badges"]

    def get_name(self, member) -> str:
        return member.user.profile.name


class InviteSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=Role.choices, default=Role.ARCHER)

    class Meta:
        model = Invite
        fields = ["id", "code", "role", "created_at", "expires_at", "used_at"]
        read_only_fields = ["id", "code", "created_at", "expires_at", "used_at"]


class ArcherNameSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("An archer needs a name"))
        return value


class ManagedArcherSerializer(serializers.Serializer):
    """What a coach may change on the profile of an archer without an account."""

    name = serializers.CharField(max_length=150, required=False)
    dominant_hand = serializers.ChoiceField(choices=Profile.Hand.choices, required=False, allow_blank=True)
    dominant_eye = serializers.ChoiceField(choices=Profile.Hand.choices, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    affiliations = AffiliationSerializer(many=True, required=False, help_text="Memberships of associations, written as a whole list")
    bow_types = serializers.ListField(child=serializers.CharField(), required=False)
    gender = serializers.ChoiceField(choices=Profile.Gender.choices, required=False, allow_blank=True)
    draw_length = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, required=False, allow_null=True, help_text="In inches")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("An archer needs a name"))
        return value

    def validate_date_of_birth(self, value):
        return check_birth_date(value)

    def validate_affiliations(self, value):
        return check_affiliations(value, self.context["request"].user, self.context.get("archer"))

    def validate_bow_types(self, value):
        return check_bow_types(value)


class ClaimCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimCode
        fields = ["code", "expires_at"]
        read_only_fields = ["code", "expires_at"]


class ArcherSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    managed = serializers.BooleanField(help_text="A profile kept by a coach, without an account")
    team_id = serializers.IntegerField(allow_null=True, help_text="A team you coach that the archer is in")
    team_name = serializers.CharField(allow_null=True)
    dominant_hand = serializers.CharField(allow_blank=True)
    dominant_eye = serializers.CharField(allow_blank=True)
    age = serializers.IntegerField(allow_null=True, help_text="Whole years; the date of birth itself is private")
    date_of_birth = serializers.DateField(allow_null=True, help_text="Only for a profile without an account, which the coach keeps")
    video_allowed = serializers.BooleanField(help_text="False for an archer under 18 whose parents' consent is not on record")
    video_consent_at = serializers.DateTimeField(allow_null=True, help_text="When a coach recorded the parents' consent for video")
    video_consent_by = serializers.CharField(allow_null=True, help_text="Who recorded it")
    avatar_allowed = serializers.BooleanField(help_text="False for an archer under 18 whose parents' consent is not on record")
    avatar_url = serializers.CharField(help_text="Empty without a picture; opens for an hour")
    details = DetailsSerializer(allow_null=True, help_text="Details for competitions; for the archer themselves and the coaches of their teams, else null")


class VideoConsentSerializer(serializers.Serializer):
    video_allowed = serializers.BooleanField()
    video_consent_at = serializers.DateTimeField(allow_null=True)
    video_consent_by = serializers.CharField(allow_null=True)


class CodePreviewSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["invite", "claim"])
    team_name = serializers.CharField()
    profile_name = serializers.CharField(allow_null=True, help_text="For a claim code: the profile you would take over")


class CurrentPasswordMixin(serializers.Serializer):
    """Changing the login needs the current password, even when signed in: a stolen phone must not be enough."""

    current_password = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError(gettext("Wrong password"))
        return value


class PasswordChangeSerializer(CurrentPasswordMixin):
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        user = self.context["request"].user
        if user.check_password(value):
            raise serializers.ValidationError(gettext("Choose a different password"))
        try:
            validate_password(value, user)
        except DjangoValidationError as e:
            raise serializers.ValidationError(list(e.messages))
        return value


class EmailChangeSerializer(PasswordProofMixin):
    new_email = serializers.EmailField()
    current_password = serializers.CharField(write_only=True, required=False, help_text="Old name of `password`, sent by apps before 0.39")

    def validate_new_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.context["request"].user.pk).exists():
            raise serializers.ValidationError(gettext("This address is not available"))
        return value

    def validate(self, attrs):
        if "current_password" in attrs and not attrs.get("password"):
            attrs["password"] = attrs.pop("current_password")
        return super().validate(attrs)


class EmailConfirmSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="The code mailed to the new address, with or without the dash")


class LinkTokenSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=[social.GOOGLE, social.APPLE])
    id_token = serializers.CharField(write_only=True, help_text="A fresh token of the provider to link")
    nonce = serializers.CharField(write_only=True, required=False, allow_blank=True, help_text="With an Apple id_token: the nonce of that sign-in")


class LinkIdentitySerializer(PasswordProofMixin):
    """The proof of the account (password, or a fresh token of a provider already on it) and the token of the one to link."""

    link = LinkTokenSerializer()


class RemoveIdentitySerializer(PasswordProofMixin):
    pass


class SetPasswordSerializer(PasswordProofMixin):
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        try:
            validate_password(value, self.context["request"].user)
        except DjangoValidationError as e:
            raise serializers.ValidationError(list(e.messages))
        return value


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(help_text="The code from the mail, with or without the dash")
    new_password = serializers.CharField(write_only=True)


class AppleSignInSerializer(serializers.Serializer):
    id_token = serializers.CharField(write_only=True, help_text="The identity token from the Sign in with Apple on the phone")
    nonce = serializers.CharField(write_only=True, help_text="The random value the app generated for this sign-in; it must be in the token (as is or as its SHA-256)")
    name = serializers.CharField(required=False, allow_blank=True, max_length=150, help_text="Apple sends the name only on the first sign-in, and not in the token; only used for a new account")
    invite_code = serializers.CharField(required=False, allow_blank=True, help_text="Only to register: an invite or claim code")


class GoogleSignInSerializer(serializers.Serializer):
    id_token = serializers.CharField(write_only=True, help_text="From the Google sign-in on the phone")
    invite_code = serializers.CharField(required=False, allow_blank=True, help_text="Only to register: an invite or claim code")
