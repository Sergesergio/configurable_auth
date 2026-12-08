from rest_framework import serializers


class TenantInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    slug = serializers.CharField(max_length=50)


class TenantKeysSerializer(serializers.Serializer):
    secret = serializers.CharField()
    publishable = serializers.CharField()


class TenantCreatedSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    slug = serializers.CharField()
    keys = TenantKeysSerializer()


class TenantSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    slug = serializers.CharField()
    is_active = serializers.BooleanField()
    created_at = serializers.DateTimeField(allow_null=True)


class KeyRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["publishable", "secret"])
    name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")


class IssuedKeySerializer(serializers.Serializer):
    kind = serializers.CharField()
    key = serializers.CharField()
