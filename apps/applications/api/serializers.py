from rest_framework import serializers


class ApplicationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.SlugField()
    name = serializers.CharField()


class WhoAmISerializer(serializers.Serializer):
    application = ApplicationSerializer()
    key_kind = serializers.ChoiceField(choices=["publishable", "secret"])
    client_ip = serializers.CharField()
