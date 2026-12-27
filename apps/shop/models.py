from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class ShopSettings(TimeStampedModel):
    """Singleton row (id=1). Read it with ShopSettings.load()."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    courier_fee = models.PositiveIntegerField(default=500)
    pickup_address = models.CharField(max_length=300, blank=True)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ShopProduct(TimeStampedModel):
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    description = models.TextField(max_length=4000, blank=True)
    photo_url = models.URLField(max_length=600, blank=True)
    photos = ArrayField(models.URLField(max_length=600), default=list, blank=True)
    category = models.CharField(max_length=60, blank=True)
    lead_time_days = models.PositiveSmallIntegerField(default=7, validators=[MinValueValidator(1),
                                                                             MaxValueValidator(90)])
    active = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ShopProductOption(TimeStampedModel):
    KINDS = [("size", "Size"), ("colour", "Colour")]

    product = models.ForeignKey(ShopProduct, on_delete=models.CASCADE, related_name="options")
    kind = models.CharField(max_length=10, choices=KINDS)
    label = models.CharField(max_length=60)
    price = models.PositiveIntegerField(default=0)
    sort_order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "label"]


class ShopOrder(TimeStampedModel):
    STEPS = ["being_made", "packed", "dispatched", "delivered"]
    DELIVERY = [("pickup", "Pickup"), ("courier", "Courier")]
    PAYMENT_STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed")]
    RETURN_RESOLUTIONS = [("refund", "Refund"), ("exchange", "Exchange"), ("declined", "Declined")]

    customer = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="shop_orders")
    delivery_method = models.CharField(max_length=10, choices=DELIVERY)
    delivery_fee = models.PositiveIntegerField(default=0)
    subtotal = models.PositiveIntegerField(default=0)
    total_amount = models.PositiveIntegerField(default=0)
    recipient_name = models.CharField(max_length=120)
    recipient_phone = models.CharField(max_length=20)
    delivery_town = models.CharField(max_length=120, blank=True)
    delivery_address = models.CharField(max_length=300, blank=True)
    lead_time_days = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, default="being_made", db_index=True)
    tracking_number = models.CharField(max_length=60, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending")
    paid_amount = models.PositiveIntegerField(null=True, blank=True)
    payment_failure_reason = models.TextField(blank=True)
    return_requested_at = models.DateTimeField(null=True, blank=True)
    return_reason = models.TextField(max_length=1000, blank=True)
    return_resolution = models.CharField(max_length=10, choices=RETURN_RESOLUTIONS, blank=True)
    return_closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class ShopOrderItem(TimeStampedModel):
    order = models.ForeignKey(ShopOrder, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(ShopProduct, null=True, on_delete=models.SET_NULL)
    option = models.ForeignKey(ShopProductOption, null=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=160)
    option_label = models.CharField(max_length=60, blank=True)
    quantity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])
    unit_price = models.PositiveIntegerField()


class ShopOrderEvent(TimeStampedModel):
    order = models.ForeignKey(ShopOrder, on_delete=models.CASCADE, related_name="events")
    event = models.CharField(max_length=200)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["created_at"]
