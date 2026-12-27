from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.airport import services
from apps.airport.models import AirportPickup, AirportPickupRate
from apps.core.permissions import IsStaff


class RateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirportPickupRate
        fields = ["id", "airport_code", "airport_name", "destination", "fare_amount", "currency"]


class PickupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirportPickup
        fields = ["id", "airport_name", "destination", "fare_amount", "currency", "arrival_at",
                  "flight_number", "passenger_count", "luggage_count", "status", "payment_status",
                  "payment_failure_reason", "created_at"]
        read_only_fields = fields


class PickupCreateSerializer(serializers.Serializer):
    rate_id = serializers.UUIDField()
    arrival_at = serializers.DateTimeField()
    passenger_count = serializers.IntegerField(min_value=1, max_value=30)
    luggage_count = serializers.IntegerField(min_value=0, max_value=50, default=0)
    flight_number = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    contact_phone = serializers.CharField(max_length=20)
    customer_notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class PickupPaySerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)


class RateListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = RateSerializer
    pagination_class = None

    def get_queryset(self):
        return AirportPickupRate.objects.filter(is_active=True)


class MyPickupsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PickupSerializer

    def get_queryset(self):
        return AirportPickup.objects.filter(customer=self.request.user)


class PickupCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = PickupCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        pickup = services.create_pickup(request.user, **s.validated_data)
        return Response(PickupSerializer(pickup).data, status=201)


class PickupPayView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from apps.core.exceptions import BusinessError

        s = PickupPaySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        pickup = AirportPickup.objects.filter(pk=pk, customer=request.user).first()
        if pickup is None:
            raise BusinessError("Pickup not found.", code="not_found")
        if pickup.payment_status == "paid":
            raise BusinessError("This pickup is already paid.", code="already_paid")
        services.start_pickup_payment(pickup, s.validated_data["phone"])
        pickup.refresh_from_db()
        return Response(PickupSerializer(pickup).data)


class PickupCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from apps.core.exceptions import BusinessError

        pickup = AirportPickup.objects.filter(pk=pk).first()
        if pickup is None:
            raise BusinessError("Pickup not found.", code="not_found")
        pickup = services.cancel_pickup(request.user, pickup)
        return Response(PickupSerializer(pickup).data)


class StaffPickupListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = PickupSerializer
    queryset = AirportPickup.objects.select_related("customer")


class StaffPickupStatusView(APIView):
    permission_classes = [IsStaff]

    def patch(self, request, pk):
        from apps.core.exceptions import BusinessError

        pickup = AirportPickup.objects.filter(pk=pk).first()
        if pickup is None:
            raise BusinessError("Pickup not found.", code="not_found")
        new_status = request.data.get("status", "")
        pickup = services.staff_set_status(request.user, pickup, new_status)
        return Response(PickupSerializer(pickup).data)
