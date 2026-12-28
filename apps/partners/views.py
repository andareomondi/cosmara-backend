from decimal import Decimal

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cars.models import Car
from apps.cars.serializers import PublicCarSerializer
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsPartner, IsSuperAdmin
from apps.partners import services
from apps.partners.models import PartnerApplication, PartnerCarSubmission
from apps.storage.services import (
    PARTNER_PRIVATE_PREFIX,
    confirm_upload,
    presign_private_upload,
    read_url,
)


class CarSubmissionSerializer(serializers.ModelSerializer):
    application_id = serializers.UUIDField(read_only=True)
    approved_car_id = serializers.UUIDField(read_only=True)
    image_urls = serializers.SerializerMethodField()

    class Meta:
        model = PartnerCarSubmission
        fields = ["id", "application_id", "position", "manufacturer", "model", "year", "type", "transmission", "fuel",
                  "seats", "payout_per_day", "fuel_consumption", "features", "description", "images", "image_urls",
                  "approved_car_id"]
        read_only_fields = ["id", "images", "image_urls"]

    def get_image_urls(self, obj):
        # Photos are stored privately. Each link expires, so reviewers always get a fresh one.
        return [read_url(key) for key in obj.images]


class ApplicationSerializer(serializers.ModelSerializer):
    cars = CarSubmissionSerializer(many=True, read_only=True)
    profile_id = serializers.UUIDField(source="user_id", read_only=True)

    class Meta:
        model = PartnerApplication
        fields = ["id", "profile_id", "status", "current_step", "first_name", "last_name", "date_of_birth", "phone",
                  "email", "car_count", "agreed_to_review", "submitted_at", "reviewed_at", "review_notes",
                  "created_at", "cars"]
        read_only_fields = ["id", "status", "current_step", "email", "agreed_to_review", "submitted_at",
                            "reviewed_at", "review_notes", "created_at", "cars"]


class PersonalSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    date_of_birth = serializers.DateField()
    phone = serializers.CharField(max_length=20)
    car_count = serializers.IntegerField(min_value=1, max_value=10)


class CarDetailsSerializer(serializers.Serializer):
    manufacturer = serializers.CharField(max_length=60)
    model = serializers.CharField(max_length=60)
    year = serializers.IntegerField(min_value=1980, max_value=2100)
    type = serializers.ChoiceField(choices=PartnerCarSubmission.TYPES)
    transmission = serializers.ChoiceField(choices=["manual", "automatic"])
    fuel = serializers.ChoiceField(choices=["petrol", "diesel", "hybrid", "electric"])
    seats = serializers.IntegerField(min_value=1, max_value=60)
    payout_per_day = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    fuel_consumption = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    features = serializers.ListField(child=serializers.CharField(max_length=80), required=False, default=list)
    description = serializers.CharField(required=False, allow_blank=True, default="")


class PhotoPresignSerializer(serializers.Serializer):
    content_type = serializers.CharField()
    size = serializers.IntegerField(min_value=1)


class PhotoConfirmSerializer(serializers.Serializer):
    key = serializers.CharField()


class MyApplicationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=ApplicationSerializer(allow_null=True))
    def get(self, request):
        app = PartnerApplication.objects.filter(user=request.user).order_by("-created_at").first()
        return Response(ApplicationSerializer(app).data if app else None)


class MyPersonalView(APIView):
    """Step 1: personal details. Creates the draft application."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=PersonalSerializer, responses=ApplicationSerializer)
    def put(self, request):
        s = PersonalSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        app = services.save_personal(request.user, d["first_name"], d["last_name"], d["date_of_birth"],
                                     d["phone"], d["car_count"])
        return Response(ApplicationSerializer(app).data)


class MyCarView(APIView):
    """Step 2: one car's details, by position (1 to car_count)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=CarDetailsSerializer, responses=CarSubmissionSerializer)
    def put(self, request, position):
        s = CarDetailsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        car = services.save_car(request.user, position, s.validated_data)
        return Response(CarSubmissionSerializer(car).data)


class MyCarPhotoPresignView(APIView):
    """Step 2: get a one-time upload URL for a car photo. Upload the file to it, then confirm the key."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=PhotoPresignSerializer)
    @extend_schema(request=PhotoPresignSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, position):
        s = PhotoPresignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(presign_private_upload(s.validated_data["content_type"], s.validated_data["size"]))


class MyCarPhotosView(APIView):
    """Step 2: replace the photo list for a car with confirmed upload keys."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=CarSubmissionSerializer)
    def put(self, request, position):
        keys = request.data.get("keys", [])
        if not isinstance(keys, list):
            raise BusinessError("Send a list of photo keys.", code="invalid")
        for key in keys:
            if not str(key).startswith(PARTNER_PRIVATE_PREFIX + "/"):
                raise BusinessError("Upload photos through the photo upload step.", code="invalid_photo")
            confirm_upload(key)
        car = services.save_car_photos(request.user, position, keys)
        return Response(CarSubmissionSerializer(car).data)


class MyStepView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=ApplicationSerializer)
    def put(self, request, step):
        if step not in (1, 2, 3):
            raise BusinessError("Step must be 1, 2 or 3.", code="invalid_step")
        return Response(ApplicationSerializer(services.set_step(request.user, step)).data)


class MySubmitView(APIView):
    """Step 3: submit for review. Nothing is listed until an admin approves it."""

    permission_classes = [IsAuthenticated]

    class _Serializer(serializers.Serializer):
        agreed = serializers.BooleanField()

    @extend_schema(request=_Serializer, responses=ApplicationSerializer)
    def post(self, request):
        s = self._Serializer(data=request.data)
        s.is_valid(raise_exception=True)
        app = services.submit(request.user, s.validated_data["agreed"])
        return Response(ApplicationSerializer(app).data)


class PartnerCarSerializer(PublicCarSerializer):
    class Meta(PublicCarSerializer.Meta):
        fields = PublicCarSerializer.Meta.fields + ["partner_payout_per_day"]


class PartnerCarsView(generics.ListAPIView):
    permission_classes = [IsPartner]
    serializer_class = PartnerCarSerializer
    pagination_class = None

    def get_queryset(self):
        return Car.objects.filter(partner=self.request.user)


class PartnerBookingsView(APIView):
    """Bookings on the partner's cars. Renter name, phone and email are never included."""

    permission_classes = [IsPartner]

    @extend_schema(responses=None)
    def get(self, request):
        from apps.bookings.models import Booking

        rows = (Booking.objects.filter(car__partner=request.user)
                .exclude(status__in=["cancelled", "failed"])
                .values("id", "car_id", "car__name", "car__model", "car__partner_payout_per_day", "pickup_date",
                        "return_date", "pickup_location", "return_location", "total_price", "status", "days")
                .order_by("pickup_date"))
        return Response(list(rows))


class StaffApplicationListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        return PartnerApplication.objects.prefetch_related("cars").exclude(status="draft")


class StaffApplicationApproveView(APIView):
    permission_classes = [IsSuperAdmin]

    class _Serializer(serializers.Serializer):
        prices = serializers.DictField(child=serializers.DecimalField(max_digits=10, decimal_places=2),
                                       required=False, default=dict)

    @extend_schema(request=_Serializer, responses=ApplicationSerializer)
    def post(self, request, pk):
        s = self._Serializer(data=request.data)
        s.is_valid(raise_exception=True)
        app = get_object_or_404(PartnerApplication, pk=pk)
        app, listed = services.approve(request.user, app, s.validated_data["prices"])
        return Response({"application": ApplicationSerializer(app).data, "cars_listed": listed})


class StaffApplicationRejectView(APIView):
    permission_classes = [IsSuperAdmin]

    class _Serializer(serializers.Serializer):
        notes = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")

    @extend_schema(request=_Serializer, responses=ApplicationSerializer)
    def post(self, request, pk):
        s = self._Serializer(data=request.data)
        s.is_valid(raise_exception=True)
        app = get_object_or_404(PartnerApplication, pk=pk)
        return Response(ApplicationSerializer(services.reject(request.user, app, s.validated_data["notes"])).data)
