from django.db import models

from apps.core.models import TimeStampedModel


class ShopSettings(TimeStampedModel):
    """Singleton row. Use ShopSettings.load() to read it."""
    courier_fee = models.PositiveIntegerField(default=500)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ShopProduct(TimeStampedModel):
    name = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    base_price = models.PositiveIntegerField()
    image_key = models.CharField(max_length=300, blank=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]


class ShopProductOption(TimeStampedModel):
    product = models.ForeignKey(ShopProduct, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=80)
    price_delta = models.IntegerField(default=0)
    in_stock = models.BooleanField(default=True)

    class Meta:
        ordering = ["label"]


class ShopOrder(TimeStampedModel):
    STATUS = [("being_made", "Being made"), ("packed", "Packed"), ("dispatched", "Dispatched"),
              ("delivered", "Delivered"), ("cancelled", "Cancelled")]
    PAYMENT_STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed"), ("refunded", "Refunded")]

    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="shop_orders")
    reference = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    delivery_address = models.TextField(blank=True)
    subtotal = models.PositiveIntegerField(default=0)
    courier_fee = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="being_made", db_index=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending")
    return_status = models.CharField(max_length=20, blank=True)
    admin_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class ShopOrderItem(TimeStampedModel):
    order = models.ForeignKey(ShopOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(ShopProduct, null=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=160)
    option_label = models.CharField(max_length=80, blank=True)
    unit_price = models.PositiveIntegerField()
    quantity = models.PositiveSmallIntegerField(default=1)


class ShopOrderEvent(TimeStampedModel):
    order = models.ForeignKey(ShopOrder, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20)
    note = models.CharField(max_length=300, blank=True)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["created_at"]
