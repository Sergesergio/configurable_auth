from rest_framework import serializers


class RoleInputSerializer(serializers.Serializer):
    description = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    permissions = serializers.ListField(child=serializers.CharField(max_length=64), max_length=100)


class RoleSerializer(serializers.Serializer):
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    permissions = serializers.ListField(child=serializers.CharField())


class RoleListSerializer(serializers.Serializer):
    roles = RoleSerializer(many=True)


class AccountRolesInputSerializer(serializers.Serializer):
    roles = serializers.ListField(child=serializers.CharField(max_length=50), max_length=20)


class AccountAuthorizationSerializer(serializers.Serializer):
    roles = serializers.ListField(child=serializers.CharField())
    permissions = serializers.ListField(child=serializers.CharField())
