from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.public import AccountNotFound
from apps.authorization.api.permissions import RequiresSecretKey
from apps.authorization.api.serializers import (
    AccountAuthorizationSerializer,
    AccountRolesInputSerializer,
    RoleInputSerializer,
    RoleListSerializer,
    RoleSerializer,
)
from apps.authorization.application.roles import (
    delete_role,
    get_authorization,
    list_roles,
    set_account_roles,
    upsert_role,
)
from apps.authorization.domain.exceptions import InvalidRoleDefinition, UnknownRoles


def actor_of(request) -> str:
    return f"api_key:{request.auth.prefix}"


def bad_request(message):
    return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)


def not_found():
    return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)


class RoleListView(APIView):
    permission_classes = [RequiresSecretKey]

    @extend_schema(
        summary="List the application's roles (secret key)", responses=RoleListSerializer
    )
    def get(self, request):
        roles = list_roles(application_id=request.user.application_id)
        return Response(RoleListSerializer({"roles": roles}).data)


class RoleDetailView(APIView):
    permission_classes = [RequiresSecretKey]

    @extend_schema(
        summary="Create a role or replace its permissions (secret key)",
        request=RoleInputSerializer,
        responses=RoleSerializer,
    )
    def put(self, request, name):
        serializer = RoleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            role = upsert_role(
                application_id=request.user.application_id,
                name=name,
                permissions=serializer.validated_data["permissions"],
                description=serializer.validated_data["description"],
                actor=actor_of(request),
            )
        except InvalidRoleDefinition as exc:
            return bad_request(str(exc))
        return Response(RoleSerializer(role).data)

    @extend_schema(
        summary="Delete a role and its assignments (secret key)", responses={204: None, 404: None}
    )
    def delete(self, request, name):
        deleted = delete_role(
            application_id=request.user.application_id, name=name, actor=actor_of(request)
        )
        if not deleted:
            return not_found()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountRolesView(APIView):
    permission_classes = [RequiresSecretKey]

    @extend_schema(
        summary="An account's roles and permissions (secret key)",
        responses=AccountAuthorizationSerializer,
    )
    def get(self, request, account_id):
        try:
            result = get_authorization(
                application_id=request.user.application_id, account_id=account_id
            )
        except AccountNotFound:
            return not_found()
        return Response(AccountAuthorizationSerializer(result).data)

    @extend_schema(
        summary="Set exactly which roles an account holds (secret key)",
        request=AccountRolesInputSerializer,
        responses=AccountAuthorizationSerializer,
    )
    def put(self, request, account_id):
        serializer = AccountRolesInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = set_account_roles(
                application_id=request.user.application_id,
                account_id=account_id,
                role_names=serializer.validated_data["roles"],
                actor=actor_of(request),
            )
        except AccountNotFound:
            return not_found()
        except (UnknownRoles, InvalidRoleDefinition) as exc:
            return bad_request(str(exc))
        return Response(AccountAuthorizationSerializer(result).data)
