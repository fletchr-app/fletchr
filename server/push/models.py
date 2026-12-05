from django.conf import settings
from django.db import models


class Device(models.Model):
    """A phone that gets notifications: its Firebase or APNs token. One person can have several, up to `MAX_DEVICES`.

    The token is an address, not a login: it only lets the server ask Firebase to show a notification on that phone.
    """

    MAX_DEVICES = 10
    ANDROID, IOS = "android", "ios"
    PLATFORMS = [(ANDROID, "Android (Firebase)"), (IOS, "iOS (APNs)")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_devices")
    token = models.CharField(max_length=512, unique=True, help_text="The Firebase token (Android) or the APNs device token (iOS)")
    platform = models.CharField(max_length=10, choices=PLATFORMS, default=ANDROID)
    app_id = models.CharField(max_length=100, blank=True, help_text="de.fletchr.app, or de.fletchr.app.dev for the debug app")
    language = models.CharField(max_length=10, default="en", help_text="The language of the notifications on this phone")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_seen_at"]

    def __str__(self):
        return f"{self.user} ({self.app_id})"


class RequestNotice(models.Model):
    """When `asker` last caused a friend request push to `asked`: at most one a day per pair, also after a decline and a
    new request (push/notify.py `friend_asked`). Rows older than a day mean nothing and are replaced."""

    asker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    asked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    sent_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["asker", "asked"], name="one_request_notice_per_pair")]
