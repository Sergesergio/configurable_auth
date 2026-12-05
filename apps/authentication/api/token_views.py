from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.public import get_client_ip
from apps.authentication.api.serializers import RefreshRequestSerializer, TokenPairSerializer
from apps.authentication.application.token_flows import refresh_session, sign_out
from apps.authentication.domain.exceptions import RateLimited, RateLimiterUnavailable
from apps.tokens.public import InvalidRefreshToken

NO_STORE = {"Cache-Control": "no-store"}


def too_many_requests(exc):
    return Response(
        {"detail": "Too many requests. Try again later."},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(exc.retry_after), **NO_STORE},
    )


def unavailable():
    return Response(
        {"detail": "Service temporarily unavailable."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
        headers=NO_STORE,
    )


class RefreshView(APIView):
    @extend_schema(
        summary="Exchange a refresh token for a new token pair",
        description=(
            "Each refresh token works once. Using one a second time ends the whole session."
        ),
        request=RefreshRequestSerializer,
        responses={200: TokenPairSerializer},
    )
    def post(self, request):
        serializer = RefreshRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            pair = refresh_session(
                refresh_token=serializer.validated_data["refresh_token"],
                application_id=request.user.application_id,
                client_ip=get_client_ip(request),
            )
        except InvalidRefreshToken:
            return Response(
                {"detail": "Invalid refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
                headers=NO_STORE,
            )
        except RateLimited as exc:
            return too_many_requests(exc)
        except RateLimiterUnavailable:
            return unavailable()
        data = {
            "token_type": "Bearer",  # nosec B105 - OAuth token type label
            "access_token": pair.access_token,
            "access_token_expires_at": pair.access_expires_at,
            "refresh_token": pair.refresh_token,
            "refresh_token_expires_at": pair.refresh_expires_at,
        }
        return Response(TokenPairSerializer(data).data, headers=NO_STORE)


class LogoutView(APIView):
    @extend_schema(
        summary="Sign out",
        description="Ends the session the refresh token belongs to. Always answers 204.",
        request=RefreshRequestSerializer,
        responses={204: None},
    )
    def post(self, request):
        serializer = RefreshRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            sign_out(
                refresh_token=serializer.validated_data["refresh_token"],
                application_id=request.user.application_id,
                client_ip=get_client_ip(request),
            )
        except RateLimited as exc:
            return too_many_requests(exc)
        except RateLimiterUnavailable:
            return unavailable()
        return Response(status=status.HTTP_204_NO_CONTENT, headers=NO_STORE)
