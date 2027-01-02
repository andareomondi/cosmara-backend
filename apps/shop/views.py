import re

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsStaff, IsSuperAdmin
from apps.payments import services as payments
from apps.payments.views import PaymentStateSerializer
from apps.shop import services
from apps.shop.models import ShopOrder, ShopProduct, ShopProductOption, ShopSettings

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class OptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopProductOption
        fields = ["id", "kind", "label", "price", "sort_order", "active"]
        read_only_fields = ["id"]


class ProductSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()

    class Meta:
        model = ShopProduct
        fields = ["id", "slug", "name", "description", "photo_url", "photos", "category", "lead_time_days",
                  "active", "options", "created_at"]
        read_only_fields = ["id"]

    def get_options(self, obj):
        opts = obj.options.all()
        if not self.context.get("include_inactive"):
            opts = opts.filter(active=True)
        return OptionSerializer(opts, many=True).data


class ProductListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProductSerializer
    pagination_class = None

    def get_queryset(self):
        return ShopProduct.objects.filter(active=True).prefetch_related("options")


class CartLinesView(APIView):
    """Current price and availability for the options in a cart. Public, so guests can see prices."""

    permission_classes = [AllowAny]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        ids = request.data.get("option_ids", [])
        if not isinstance(ids, list):
            raise ValidationError({"option_ids": ["Send a list of option ids."]})
        lines = services.load_cart_lines(ids)
        return Response([{"option_id": str(o.pk), "product_id": str(o.product_id), "slug": o.product.slug,
                          "product_name": o.product.name, "option_kind": o.kind, "label": o.label,
                          "price": o.price, "photo_url": o.product.photo_url,
                          "lead_time_days": o.product.lead_time_days} for o in lines])


class OrderLineSerializer(serializers.Serializer):
    option_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=10)


class OrderCreateSerializer(serializers.Serializer):
    lines = OrderLineSerializer(many=True, min_length=1)
    recipient_name = serializers.CharField(min_length=2, max_length=120)
    recipient_phone = serializers.CharField(min_length=9, max_length=20)
    delivery_method = serializers.ChoiceField(choices=["pickup", "courier"])
    delivery_town = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    delivery_address = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class OrderSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()

    class Meta:
        model = ShopOrder
        fields = ["id", "delivery_method", "delivery_fee", "subtotal", "total_amount", "recipient_name",
                  "recipient_phone", "delivery_town", "delivery_address", "lead_time_days", "status",
                  "tracking_number", "delivered_at", "payment_status", "paid_amount", "return_requested_at",
                  "return_reason", "return_resolution", "return_closed_at", "items", "created_at"]
        read_only_fields = fields

    def get_items(self, obj):
        return [{"product_name": i.product_name, "option_label": i.option_label, "quantity": i.quantity,
                 "unit_price": i.unit_price} for i in obj.items.all()]


class OrderCreateView(APIView):
    """Place an order. Sign in first so the order is linked to your account."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=OrderCreateSerializer, responses=OrderSerializer)
    def post(self, request):
        s = OrderCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        order = services.place_order(request.user, d["lines"], d["recipient_name"], d["recipient_phone"],
                                     d["delivery_method"], d["delivery_town"], d["delivery_address"])
        return Response(OrderSerializer(order).data, status=201)


class MyOrdersView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return ShopOrder.objects.filter(customer=self.request.user).prefetch_related("items")


class OrderPayView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=PaymentStateSerializer)
    def post(self, request, pk):
        get_object_or_404(ShopOrder, pk=pk, customer=request.user)
        return Response(payments.initiate(request.user, "shop", pk, phone=request.data.get("phone")))


class _ReturnSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000)


class OrderReturnView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=_ReturnSerializer, responses=OrderSerializer)
    def post(self, request, pk):
        s = _ReturnSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order = get_object_or_404(ShopOrder, pk=pk, customer=request.user)
        order = services.request_return(request.user, order, s.validated_data["reason"])
        return Response(OrderSerializer(order).data)


# ---- staff ----

class StaffOrderListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return ShopOrder.objects.prefetch_related("items").select_related("customer")


class _StepSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ShopOrder.STEPS)
    tracking_number = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")


class StaffOrderStepView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(request=_StepSerializer, responses=OrderSerializer)
    def patch(self, request, pk):
        s = _StepSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order = get_object_or_404(ShopOrder, pk=pk)
        order = services.staff_advance(request.user, order, s.validated_data["status"],
                                       s.validated_data["tracking_number"])
        return Response(OrderSerializer(order).data)


class _ResolveSerializer(serializers.Serializer):
    resolution = serializers.ChoiceField(choices=["refund", "exchange", "declined"])


class StaffOrderReturnView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(request=_ResolveSerializer, responses=OrderSerializer)
    def post(self, request, pk):
        s = _ResolveSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order = get_object_or_404(ShopOrder, pk=pk)
        order = services.resolve_return(request.user, order, s.validated_data["resolution"])
        return Response(OrderSerializer(order).data)


class StaffProductListCreateView(APIView):
    """Create a product with its options in one call. Options left out are deactivated, not deleted."""

    permission_classes = [IsStaff]

    @extend_schema(request=ProductSerializer, responses=ProductSerializer(many=True))
    def get(self, request):
        products = ShopProduct.objects.prefetch_related("options").all()
        return Response(ProductSerializer(products, many=True, context={"include_inactive": True}).data)

    @extend_schema(request=ProductSerializer, responses=ProductSerializer)
    def post(self, request):
        return self._save(request, None)

    def _save(self, request, product):
        s = ProductSerializer(product, data=request.data, partial=product is not None, context={})
        s.is_valid(raise_exception=True)
        data = s.validated_data
        options = request.data.get("options", [])
        slug = data.get("slug") or slugify(data.get("name", ""))[:80]
        if not SLUG_RE.match(slug):
            raise ValidationError({"slug": ["Use lowercase letters, digits and hyphens."]})
        if not options or not any(o.get("active", True) for o in options):
            raise ValidationError({"options": ["Add at least one active option."]})
        for o in options:
            if o.get("kind") not in ("size", "colour"):
                raise ValidationError({"options": ["Kind must be size or colour."]})
            if not o.get("label") or len(o["label"]) > 60:
                raise ValidationError({"options": ["Each option needs a label of up to 60 characters."]})
            if not (0 <= int(o.get("price", 0)) <= 10_000_000):
                raise ValidationError({"options": ["Option prices must be between 0 and 10,000,000."]})
        fields = {k: v for k, v in data.items() if k != "slug"}
        try:
            with transaction.atomic():
                if product is None:
                    product = ShopProduct.objects.create(slug=slug, **fields)
                else:
                    for k, v in fields.items():
                        setattr(product, k, v)
                    product.slug = slug
                    product.save()
                record("shop.product_saved", "shop_product", product.pk, actor=request.user,
                       slug=slug, fields=sorted(fields))
                keep = []
                for i, o in enumerate(options):
                    obj, _ = ShopProductOption.objects.update_or_create(
                        product=product, id=o.get("id") or None,
                        defaults={"kind": o["kind"], "label": o["label"], "price": int(o.get("price", 0)),
                                  "sort_order": int(o.get("sort_order", i)), "active": bool(o.get("active", True))})
                    keep.append(obj.pk)
                product.options.exclude(pk__in=keep).update(active=False)
        except IntegrityError:
            raise BusinessError("Another product already uses that web address.", code="slug_taken")
        return Response(ProductSerializer(product, context={"include_inactive": True}).data,
                        status=201 if request.method == "POST" else 200)


class StaffProductDetailView(StaffProductListCreateView):
    permission_classes = [IsStaff]

    @extend_schema(responses=ProductSerializer)
    def get(self, request, pk):
        product = get_object_or_404(ShopProduct, pk=pk)
        return Response(ProductSerializer(product, context={"include_inactive": True}).data)

    @extend_schema(request=ProductSerializer, responses=ProductSerializer)
    def patch(self, request, pk):
        product = get_object_or_404(ShopProduct, pk=pk)
        return self._save(request, product)


class StaffSettingsView(APIView):
    permission_classes = [IsSuperAdmin]

    class _Serializer(serializers.ModelSerializer):
        class Meta:
            model = ShopSettings
            fields = ["courier_fee", "pickup_address"]

    @extend_schema(responses=_Serializer)
    def get(self, request):
        return Response(self._Serializer(ShopSettings.load()).data)

    @extend_schema(request=_Serializer, responses=_Serializer)
    def patch(self, request):
        settings_row = ShopSettings.load()
        s = self._Serializer(settings_row, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        record("shop.settings_updated", "shop_settings", settings_row.pk, actor=request.user,
               fields=sorted(s.validated_data))
        return Response(s.data)


class PublicSettingsView(APIView):
    """Courier fee and pickup address, shown at checkout. Public."""

    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        row = ShopSettings.load()
        return Response({"courier_fee": row.courier_fee, "pickup_address": row.pickup_address or None})
