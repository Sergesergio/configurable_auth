from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.api.bearer import AccessTokenAuthentication
from apps.authentication.api.token_views import NO_STORE
from apps.authentication.application.current_session import (
    end_current_session,
    get_current_session,
)


class CurrentSessionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    account_id = serializers.UUIDField()
    application_id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    user_agent = serializers.CharField(allow_blank=True)


class CurrentSessionView(APIView):
    authentication_classes = [AccessTokenAuthentication]

    @extend_schema(
        summary="The session this access token belongs to", responses=CurrentSessionSerializer
    )
    def get(self, request):
        principal = request.user
        session = get_current_session(
            account_id=principal.account_id,
            application_id=principal.application_id,
            session_id=principal.session_id,
        )
        if session is None:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND, headers=NO_STORE
            )
        return Response(CurrentSessionSerializer(session).data, headers=NO_STORE)

    @extend_schema(
        summary="Sign out of this session",
        description="Ends only this session; the account's other sessions keep working.",
        responses={204: None},
    )
    def delete(self, request):
        principal = request.user
        end_current_session(account_id=principal.account_id, session_id=principal.session_id)
        return Response(status=status.HTTP_204_NO_CONTENT, headers=NO_STORE)
