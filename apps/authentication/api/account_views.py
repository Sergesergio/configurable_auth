from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.public import get_client_ip
from apps.authentication.api.bearer import AccessTokenAuthentication
from apps.authentication.api.serializers import (
    AcceptedSerializer,
    IdentitySerializer,
    MeSerializer,
    RequestOtpSerializer,
    SessionListSerializer,
    VerifyOtpSerializer,
)
from apps.authentication.api.token_views import NO_STORE, too_many_requests, unavailable
from apps.authentication.api.views import RequestOtpView
from apps.authentication.application.account_flows import (
    get_profile,
    list_sessions,
    revoke_account_session,
)
from apps.authentication.application.verification_flows import complete_link_identity
from apps.authentication.domain.exceptions import ProofInvalid, RateLimited, RateLimiterUnavailable
from apps.authentication.public import OtpPurpose
from apps.identities.public import IdentityAlreadyExists, InvalidIdentityValue


class MeView(APIView):
    authentication_classes = [AccessTokenAuthentication]

    @extend_schema(summary="The signed-in account and its identities", responses=MeSerializer)
    def get(self, request):
        principal = request.user
        profile = get_profile(
            account_id=principal.account_id,
            application_id=principal.application_id,
            session_id=principal.session_id,
        )
        return Response(MeSerializer(profile).data, headers=NO_STORE)


class LinkOtpView(RequestOtpView):
    """Request a code to prove ownership of another email or phone. Needs a bearer token."""

    authentication_classes = [AccessTokenAuthentication]
    purpose = OtpPurpose.LINK_IDENTITY

    @extend_schema(
        summary="Request a code to link another email or phone",
        description="Always answers 202 for a valid request, whether or not the identity exists.",
        request=RequestOtpSerializer,
        responses={202: AcceptedSerializer},
    )
    def post(self, request):
        return super().post(request)


class LinkVerifyView(APIView):
    authentication_classes = [AccessTokenAuthentication]

    @extend_schema(
        summary="Link an email or phone to the signed-in account",
        description="Answers 409 if the identity already belongs to an account.",
        request=VerifyOtpSerializer,
        responses={201: IdentitySerializer},
    )
    def post(self, request):
        serializer = VerifyOtpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        principal = request.user
        try:
            identity = complete_link_identity(
                application_id=principal.application_id,
                account_id=principal.account_id,
                kind=data["kind"],
                value=data["value"],
                code=data["code"],
                client_ip=get_client_ip(request),
            )
        except ProofInvalid:
            return Response(
                {"detail": "Invalid or expired code."},
                status=status.HTTP_400_BAD_REQUEST,
                headers=NO_STORE,
            )
        except InvalidIdentityValue as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST, headers=NO_STORE
            )
        except IdentityAlreadyExists:
            return Response(
                {"detail": "This identity already belongs to an account."},
                status=status.HTTP_409_CONFLICT,
                headers=NO_STORE,
            )
        except RateLimited as exc:
            return too_many_requests(exc)
        except RateLimiterUnavailable:
            return unavailable()
        return Response(
            IdentitySerializer(identity).data, status=status.HTTP_201_CREATED, headers=NO_STORE
        )


class SessionListView(APIView):
    authentication_classes = [AccessTokenAuthentication]

    @extend_schema(summary="Your active sessions", responses=SessionListSerializer)
    def get(self, request):
        principal = request.user
        sessions = list_sessions(
            account_id=principal.account_id, current_session_id=principal.session_id
        )
        return Response(SessionListSerializer({"sessions": sessions}).data, headers=NO_STORE)


class SessionDetailView(APIView):
    authentication_classes = [AccessTokenAuthentication]

    @extend_schema(
        summary="Sign out one of your sessions",
        description="Works for the current session too (it then behaves like a sign-out).",
        responses={204: None, 404: None},
    )
    def delete(self, request, session_id):
        revoked = revoke_account_session(account_id=request.user.account_id, session_id=session_id)
        if not revoked:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND, headers=NO_STORE
            )
        return Response(status=status.HTTP_204_NO_CONTENT, headers=NO_STORE)
