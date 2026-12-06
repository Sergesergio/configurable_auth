from rest_framework.permissions import BasePermission


class RequiresSecretKey(BasePermission):
    """Management endpoints are for the integrator's servers, never for browsers or phones."""

    message = "This endpoint requires a secret API key."

    def has_permission(self, request, view):
        user = request.user
        return bool(getattr(user, "is_authenticated", False) and getattr(user, "is_secret", False))
