from rest_framework import serializers


class RequestOtpSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["email", "phone"])
    value = serializers.CharField(max_length=320)


class AcceptedSerializer(serializers.Serializer):
    detail = serializers.CharField()
