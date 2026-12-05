from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.public import get_client_ip
from apps.authentication.api.serializers import AcceptedSerializer, RequestOtpSerializer
from apps.authentication.public import (
    OtpCooldownActive,
    OtpPurpose,
    RateLimited,
    RateLimiterUnavailable,
    request_otp,
)
from apps.identities.public import InvalidIdentityValue

ACCEPTED = {"detail": "If this request can be processed, a code is on its way."}


class RequestOtpView(APIView):
    """Shared by registration and login. The answer never depends on the identity existing."""

    purpose = None

    @extend_schema(request=RequestOtpSerializer, responses={202: AcceptedSerializer})
    def post(self, request):
        serializer = RequestOtpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            request_otp(
                application_id=request.user.application_id,
                kind=serializer.validated_data["kind"],
                value=serializer.validated_data["value"],
                purpose=self.purpose,
                client_ip=get_client_ip(request),
            )
        except InvalidIdentityValue as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except (RateLimited, OtpCooldownActive) as exc:
            return Response(
                {"detail": "Too many requests. Try again later."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(exc.retry_after)},
            )
        except RateLimiterUnavailable:
            return Response(
                {"detail": "Service temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class RegistrationOtpView(RequestOtpView):
    purpose = OtpPurpose.REGISTRATION

    @extend_schema(
        summary="Request a registration code",
        description="Always answers 202 for a valid request, whether or not the identity exists.",
        request=RequestOtpSerializer,
        responses={202: AcceptedSerializer},
    )
    def post(self, request):
        return super().post(request)


class LoginOtpView(RequestOtpView):
    purpose = OtpPurpose.LOGIN

    @extend_schema(
        summary="Request a login code",
        description="Always answers 202 for a valid request, whether or not the identity exists.",
        request=RequestOtpSerializer,
        responses={202: AcceptedSerializer},
    )
    def post(self, request):
        return super().post(request)
