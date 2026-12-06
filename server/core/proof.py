"""The proof that it is the owner at the phone, for changes a stolen phone must not be enough for (ADR 0013)."""

from django.utils.translation import gettext
from rest_framework import serializers

from . import social


def fresh_claims(provider, id_token, nonce=""):
    """The claims of a fresh token of `provider`, or None when the provider is off here or the token is no good."""
    if not social.enabled(provider) or not id_token:
        return None
    try:
        return social.verify_apple(id_token, nonce) if provider == social.APPLE else social.verify_google(id_token)
    except social.SocialError:
        return None


class PasswordProofMixin(serializers.Serializer):
    """My password, or for an account without one (made with Google or Apple) a fresh token of a provider linked to it."""

    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    id_token = serializers.CharField(write_only=True, required=False, allow_blank=True, help_text="Instead of the password, for an account that signs in with Google or Apple")
    provider = serializers.ChoiceField(choices=[social.GOOGLE, social.APPLE], required=False, help_text="Who issued the id_token; google when left out")
    nonce = serializers.CharField(write_only=True, required=False, allow_blank=True, help_text="With an Apple id_token: the nonce of that sign-in")
    authorization_code = serializers.CharField(write_only=True, required=False, allow_blank=True, help_text="With an Apple id_token when deleting the account: the one-time code of that sign-in, so the server can revoke the Apple token")

    def validate(self, attrs):
        user = self.context["request"].user
        if user.has_usable_password():
            if not user.check_password(attrs.get("password", "")):
                raise serializers.ValidationError({"password": gettext("Wrong password")})
        else:
            provider = attrs.get("provider", social.GOOGLE)
            claims = fresh_claims(provider, attrs.get("id_token"), attrs.get("nonce", ""))
            if claims is None or not user.social_identities.filter(provider=provider, subject=claims.sub).exists():
                raise serializers.ValidationError({"id_token": gettext("Confirm with %(provider)s first") % {"provider": social.PROVIDER_NAMES[provider]}})
        return attrs
