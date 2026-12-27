from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsStaff
from apps.shop import services
from apps.shop.models import ShopOrder, ShopProduct, ShopProductOption


class OptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopProductOption
        fields = ["id", "label", "price_delta", "in_stock"]


class ProductSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, read_only=True)

    class Meta:
        model = ShopProduct
        fields = ["id", "name", "slug", "description", "base_price", "image_key", "options"]


class ProductListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProductSerializer
    pagination_class = None

    def get_queryset(self):
        return ShopProduct.objects.filter(is_published=True).prefetch_related("options")


class OrderLineSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    option_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    quantity = serializers.IntegerField(min_value=1, max_value=50)


class OrderCreateSerializer(serializers.Serializer):
    lines = OrderLineSerializer(many=True)
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    delivery_address = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class OrderCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "public_write"

    def post(self, request):
        s = OrderCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data
        lines = []
        for line in data["lines"]:
            product = ShopProduct.objects.filter(pk=line["product_id"], is_published=True).first()
            if product is None:
                raise BusinessError("A product in your basket is no longer available.", code="product_unavailable")
            option = None
            if line["option_id"]:
                option = ShopProductOption.objects.filter(pk=line["option_id"], product=product).first()
                if option is None:
                    raise BusinessError("Choose a valid option.", code="invalid_option")
            lines.append({"product": product, "option": option, "quantity": line["quantity"]})
        customer = request.user if request.user.is_authenticated else None
        order = services.create_order(lines, data["name"], data["email"], data["phone"],
                                      data["delivery_address"], customer=customer)
        return Response({"reference": order.reference, "total": order.total,
                         "courier_fee": order.courier_fee}, status=201)


class StaffOrderListView(generics.ListAPIView):
    permission_classes = [IsStaff]

    class _Serializer(serializers.ModelSerializer):
        class Meta:
            model = ShopOrder
            fields = ["id", "reference", "name", "email", "phone", "delivery_address", "subtotal",
                      "courier_fee", "total", "status", "payment_status", "return_status", "created_at"]

    serializer_class = _Serializer
    queryset = ShopOrder.objects.all()


class StaffOrderStatusView(APIView):
    permission_classes = [IsStaff]

    def patch(self, request, pk):
        order = ShopOrder.objects.filter(pk=pk).first()
        if order is None:
            raise BusinessError("Order not found.", code="not_found")
        order = services.staff_advance(request.user, order, request.data.get("status", ""),
                                       request.data.get("note", ""))
        return Response({"reference": order.reference, "status": order.status})
