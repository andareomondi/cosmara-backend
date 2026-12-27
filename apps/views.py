from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin
from apps.storage import services


class PresignSerializer(serializers.Serializer):
    purpose = serializers.ChoiceField(choices=list(services.PUBLIC_PREFIXES))
    content_type = serializers.CharField(max_length=40)
    size = serializers.IntegerField(min_value=1)


class StaffPresignView(APIView):
    """Super admins request an upload URL for a catalogue image (cars, shop, gallery, tours)."""

    permission_classes = [IsSuperAdmin]

    def post(self, request):
        serializer = PresignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            data = services.presign_public_upload(**serializer.validated_data)
        except ValueError as exc:
            raise BusinessError(str(exc), code="invalid_upload")
        return Response(data)


class ConfirmUploadSerializer(serializers.Serializer):
    key = serializers.CharField(max_length=500)
    content_type = serializers.CharField(max_length=40)
    size = serializers.IntegerField(min_value=1)


class StaffConfirmUploadView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        serializer = ConfirmUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            url = services.confirm_upload(**serializer.validated_data)
        except ValueError as exc:
            raise BusinessError(str(exc), code="invalid_upload")
        return Response({"public_url": url})
