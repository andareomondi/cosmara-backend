from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin
from apps.storage import services


class StaffPresignView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        prefix = request.data.get("prefix", "")
        try:
            size = int(request.data.get("size", 0))
        except (TypeError, ValueError):
            raise BusinessError("Invalid file size.", code="invalid_image")
        data = services.presign_public_upload(prefix, request.data.get("content_type", ""), size)
        return Response(data)


class StaffConfirmUploadView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        return Response(services.confirm_upload(request.data.get("key", "")))
