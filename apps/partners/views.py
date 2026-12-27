from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cars.models import Car
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsPartner, IsStaff, IsSuperAdmin
from apps.partners import services
from apps.partners.models import PartnerApplication, PartnerCarSubmission
from apps.storage.services import (
    PARTNER_PRIVATE_PREFIX,
    confirm_upload,
    presign_private_upload,
)


class CarSubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PartnerCarSubmission
        fields = ["id", "manufacturer", "model", "year", "car_type", "transmission", "fuel", "seats",
                  "payout_per_day", "photo_keys"]
        read_only_fields = ["id", "photo_keys"]


class ApplicationSerializer(serializers.ModelSerializer):
    cars = CarSubmissionSerializer(many=True, read_only=True)

    class Meta:
        model = PartnerApplication
        fields = ["id", "status", "first_name", "last_name", "date_of_birth", "phone", "email", "car_count",
                  "agreed_to_review", "submitted_at", "review_notes", "cars"]
        read_only_fields = ["id", "status", "submitted_at", "review_notes"]


def _own_application(user):
    app, _ = PartnerApplication.objects.get_or_create(user=user, status="draft")
    return app


class MyApplicationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        app = PartnerApplication.objects.filter(user=request.user).order_by("-created_at").first()
        if app is None:
            return Response(None)
        return Response(ApplicationSerializer(app).data)

    def patch(self, request):
        app = _own_application(request.user)
        if app.status != "draft":
            raise BusinessError("This application has already been submitted.", code="invalid_state")
        s = ApplicationSerializer(app, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(ApplicationSerializer(app).data)


class MyApplicationCarsView(APIView):
    """Replace the draft's car list in one call. Photos are added through the presign endpoint."""
    permission_classes = [IsAuthenticated]

    def put(self, request):
        app = _own_application(request.user)
        if app.status != "draft":
            raise BusinessError("This application has already been submitted.", code="invalid_state")
        s = CarSubmissionSerializer(data=request.data.get("cars", []), many=True)
        s.is_valid(raise_exception=True)
        app.cars.all().delete()
        for item in s.validated_data:
            PartnerCarSubmission.objects.create(application=app, **item)
        return Response(ApplicationSerializer(app).data)


class MyApplicationCarPhotoView(APIView):
    """Presign a private upload, then confirm it and attach it to a car submission."""
    permission_classes = [IsAuthenticated]

    def post(self, request, car_id):
        app = _own_application(request.user)
        if app.status != "draft":
            raise BusinessError("This application has already been submitted.", code="invalid_state")
        car = PartnerCarSubmission.objects.filter(pk=car_id, application=app).first()
        if car is None:
            raise BusinessError("Car not found.", code="not_found")
        if request.data.get("key"):
            key = request.data["key"]
            if not key.startswith(PARTNER_PRIVATE_PREFIX + "/"):
                raise BusinessError("Invalid upload key.", code="invalid_key")
            confirm_upload(key)
            car.photo_keys = [*car.photo_keys, key]
            car.save(update_fields=["photo_keys", "updated_at"])
            return Response(CarSubmissionSerializer(car).data)
        try:
            size = int(request.data.get("size", 0))
        except (TypeError, ValueError):
            raise BusinessError("Invalid file size.", code="invalid_image")
        return Response(presign_private_upload(request.data.get("content_type", ""), size))


class MyApplicationSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        app = _own_application(request.user)
        services.submit(app)
        return Response(ApplicationSerializer(app).data)


class StaffApplicationListView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        apps = PartnerApplication.objects.prefetch_related("cars").filter(status="submitted")
        return Response(ApplicationSerializer(apps, many=True).data)


class StaffApplicationApproveView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        app = PartnerApplication.objects.filter(pk=pk).first()
        if app is None:
            raise BusinessError("Application not found.", code="not_found")
        prices = {str(k): int(v) for k, v in (request.data.get("prices") or {}).items()}
        app = services.approve(request.user, app, prices)
        return Response(ApplicationSerializer(app).data)


class StaffApplicationRejectView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        app = PartnerApplication.objects.filter(pk=pk).first()
        if app is None:
            raise BusinessError("Application not found.", code="not_found")
        app = services.reject(request.user, app, request.data.get("notes", ""))
        return Response(ApplicationSerializer(app).data)


class PartnerCarsView(APIView):
    permission_classes = [IsPartner]

    def get(self, request):
        cars = Car.objects.filter(partner=request.user).values(
            "id", "name", "model", "year", "partner_payout_per_day", "available")
        return Response(list(cars))


class PartnerBookingsView(APIView):
    permission_classes = [IsPartner]

    def get(self, request):
        from apps.bookings.models import Booking

        rows = (Booking.objects.filter(car__partner=request.user)
                .exclude(status__in=["cancelled", "failed"])
                .values("car_id", "pickup_at", "return_at", "status")
                .order_by("pickup_at"))
        return Response(list(rows))
