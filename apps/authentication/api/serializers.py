from rest_framework import serializers


class RequestOtpSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["email", "phone"])
    value = serializers.CharField(max_length=320)


class AcceptedSerializer(serializers.Serializer):
    detail = serializers.CharField()


class RefreshRequestSerializer(serializers.Serializer):
    refresh_token = serializers.CharField(max_length=200)


class TokenPairSerializer(serializers.Serializer):
    token_type = serializers.CharField()
    access_token = serializers.CharField()
    access_token_expires_at = serializers.DateTimeField()
    refresh_token = serializers.CharField()
    refresh_token_expires_at = serializers.DateTimeField()


class VerifyOtpSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["email", "phone"])
    value = serializers.CharField(max_length=320)
    code = serializers.CharField(max_length=12)


class AuthSuccessSerializer(TokenPairSerializer):
    account_id = serializers.UUIDField()


class IdentitySerializer(serializers.Serializer):
    kind = serializers.CharField()
    value = serializers.CharField()
    verified_at = serializers.DateTimeField(allow_null=True)


class MeSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    application_id = serializers.UUIDField()
    session_id = serializers.UUIDField()
    identities = IdentitySerializer(many=True)
    roles = serializers.ListField(child=serializers.CharField())
    permissions = serializers.ListField(child=serializers.CharField())


class SessionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    user_agent = serializers.CharField(allow_blank=True)
    current = serializers.BooleanField()


class SessionListSerializer(serializers.Serializer):
    sessions = SessionSerializer(many=True)
