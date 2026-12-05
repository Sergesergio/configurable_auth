from rest_framework import serializers


class JwksSerializer(serializers.Serializer):
    keys = serializers.ListField(child=serializers.DictField())
