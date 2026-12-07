from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.public import AccountNotFound
from apps.authentication.api.permissions import RequiresSecretKey
from apps.authentication.api.token_views import NO_STORE
from apps.authentication.application.account_management import (
    change_account_status,
    erase_account,
    export_account_data,
    get_account_summary,
)


def actor_of(request) -> str:
    return f"api_key:{request.auth.prefix}"


def not_found():
    return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND, headers=NO_STORE)


class AccountDetailView(APIView):
    permission_classes = [RequiresSecretKey]

    @extend_schema(
        summary="An account's status, identities and roles (secret key)",
        responses=OpenApiTypes.OBJECT,
    )
    def get(self, request, account_id):
        try:
            summary = get_account_summary(
                application_id=request.user.application_id, account_id=account_id
            )
        except AccountNotFound:
            return not_found()
        return Response(summary, headers=NO_STORE)

    @extend_schema(
        summary="Erase an account and its personal data (secret key)",
        description=(
            "Deletes the account with its identities, sessions, tokens and role assignments, "
            "and scrubs IP addresses and fingerprints from its audit events. Cannot be undone."
        ),
        responses={204: None, 404: None},
    )
    def delete(self, request, account_id):
        try:
            erase_account(
                application_id=request.user.application_id,
                account_id=account_id,
                actor=actor_of(request),
            )
        except AccountNotFound:
            return not_found()
        return Response(status=status.HTTP_204_NO_CONTENT, headers=NO_STORE)


class AccountStatusView(APIView):
    permission_classes = [RequiresSecretKey]
    active = True

    def post(self, request, account_id):
        try:
            result = change_account_status(
                application_id=request.user.application_id,
                account_id=account_id,
                active=self.active,
                actor=actor_of(request),
            )
        except AccountNotFound:
            return not_found()
        return Response(result, headers=NO_STORE)


class AccountDisableView(AccountStatusView):
    active = False

    @extend_schema(
        summary="Disable an account (secret key)",
        description="Its sessions stop working at once and it cannot sign in. Reversible.",
        request=None,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request, account_id):
        return super().post(request, account_id)


class AccountEnableView(AccountStatusView):
    active = True

    @extend_schema(
        summary="Re-enable a disabled account (secret key)",
        request=None,
        responses=OpenApiTypes.OBJECT,
    )
    def post(self, request, account_id):
        return super().post(request, account_id)


class AccountExportView(APIView):
    permission_classes = [RequiresSecretKey]

    @extend_schema(
        summary="Export everything held about an account (secret key)",
        description="For data-access requests. The export itself is recorded in the audit trail.",
        responses=OpenApiTypes.OBJECT,
    )
    def get(self, request, account_id):
        try:
            data = export_account_data(
                application_id=request.user.application_id,
                account_id=account_id,
                actor=actor_of(request),
            )
        except AccountNotFound:
            return not_found()
        return Response(data, headers=NO_STORE)
