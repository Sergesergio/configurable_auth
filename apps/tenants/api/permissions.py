from django.conf import settings
from rest_framework.permissions import BasePermission


class RequiresPlatformKey(BasePermission):
    """Only the SECRET key of the platform application may register tenants.

    The platform application is the one named by PLATFORM_APPLICATION_ID. While that setting is
    empty, tenant registration is switched off for everyone.
    """

    message = "This endpoint requires the platform's secret API key."

    def has_permission(self, request, view):
        platform_id = settings.PLATFORM_APPLICATION_ID
        user = request.user
        return bool(
            platform_id
            and getattr(user, "is_authenticated", False)
            and getattr(user, "is_secret", False)
            and str(user.application_id) == str(platform_id)
        )
