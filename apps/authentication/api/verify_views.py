from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.public import get_client_ip
from apps.authentication.api.serializers import AuthSuccessSerializer, VerifyOtpSerializer
from apps.authentication.api.token_views import NO_STORE, too_many_requests, unavailable
from apps.authentication.application.verification_flows import complete_login, complete_registration
from apps.authentication.domain.exceptions import ProofInvalid, RateLimited, RateLimiterUnavailable
from apps.identities.public import IdentityAlreadyExists, InvalidIdentityValue

BEARER = "Bearer"


def run_flow(request, flow, success_status):
    """Validate the request, run a sign-in flow and translate its outcome to an HTTP answer."""
    serializer = VerifyOtpSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        result = flow(
            application_id=request.user.application_id,
            kind=data["kind"],
            value=data["value"],
            code=data["code"],
            client_ip=get_client_ip(request),
            user_agent=request.headers.get("User-Agent", ""),
        )
    except ProofInvalid:
        return Response(
            {"detail": "Invalid or expired code."},
            status=status.HTTP_400_BAD_REQUEST,
            headers=NO_STORE,
        )
    except InvalidIdentityValue as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST, headers=NO_STORE)
    except IdentityAlreadyExists:
        return Response(
            {"detail": "This identity is already registered. Sign in instead."},
            status=status.HTTP_409_CONFLICT,
            headers=NO_STORE,
        )
    except RateLimited as exc:
        return too_many_requests(exc)
    except RateLimiterUnavailable:
        return unavailable()
    tokens = result.tokens
    body = {
        "account_id": result.account_id,
        "token_type": BEARER,
        "access_token": tokens.access_token,
        "access_token_expires_at": tokens.access_expires_at,
        "refresh_token": tokens.refresh_token,
        "refresh_token_expires_at": tokens.refresh_expires_at,
    }
    return Response(AuthSuccessSerializer(body).data, status=success_status, headers=NO_STORE)


class RegistrationVerifyView(APIView):
    @extend_schema(
        summary="Complete registration with a code",
        description=(
            "Creates the account and its verified identity, then signs the user in. "
            "Answers 409 if the identity was registered in the meantime."
        ),
        request=VerifyOtpSerializer,
        responses={201: AuthSuccessSerializer},
    )
    def post(self, request):
        return run_flow(request, complete_registration, status.HTTP_201_CREATED)


class LoginVerifyView(APIView):
    @extend_schema(
        summary="Complete login with a code",
        description="Signs an existing user in. Login never creates an account.",
        request=VerifyOtpSerializer,
        responses={200: AuthSuccessSerializer},
    )
    def post(self, request):
        return run_flow(request, complete_login, status.HTTP_200_OK)
