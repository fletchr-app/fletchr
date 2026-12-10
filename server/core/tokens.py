"""Refresh tokens: a short grace after a rotation, and signing a user out everywhere."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.serializers import TokenRefreshSerializer as SimpleJWTRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import RotatedRefresh

# The answer to a refresh can get lost (network switch, app killed before it saved the new token). The server has
# revoked the old token by then, so without a grace the phone is signed out for good. Counted from the first rotation.
ROTATION_GRACE = timedelta(minutes=2)


class GraceRefreshToken(RefreshToken):
    def check_blacklist(self):
        # Only a rotation earns the grace; logout, a new password and a transfer revoke without leaving a row.
        if RotatedRefresh.objects.filter(jti=self.payload["jti"], rotated_at__gt=timezone.now() - ROTATION_GRACE).exists():
            return
        super().check_blacklist()


# Keeps simplejwt's name: the API schema names its component after the class.
class TokenRefreshSerializer(SimpleJWTRefreshSerializer):
    token_class = GraceRefreshToken

    @transaction.atomic
    def validate(self, attrs):
        old = self.token_class(attrs["refresh"])
        data = super().validate(attrs)
        RotatedRefresh.objects.filter(rotated_at__lte=timezone.now() - ROTATION_GRACE).delete()
        RotatedRefresh.objects.get_or_create(jti=old.payload["jti"], defaults={"user_id": old.payload["user_id"]})
        return data


def revoke_all(user):
    """Every refresh token of the user stops working, the just rotated ones too."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
    RotatedRefresh.objects.filter(user=user).delete()
