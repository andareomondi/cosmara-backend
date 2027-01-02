from django.contrib import admin

from apps.core.admin import BaseAdmin, ReadOnlyAdmin

from .models import (
    ShopOrder,
    ShopOrderEvent,
    ShopOrderItem,
    ShopProduct,
    ShopProductOption,
    ShopSettings,
)


class ShopProductOptionInline(admin.TabularInline):
    model = ShopProductOption
    extra = 0


class ShopOrderItemInline(admin.TabularInline):
    model = ShopOrderItem
    extra = 0
    readonly_fields = ("product", "option", "product_name", "option_label", "quantity", "unit_price")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class ShopOrderEventInline(admin.TabularInline):
    model = ShopOrderEvent
    extra = 0
    readonly_fields = ("event", "actor", "created_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ShopSettings)
class ShopSettingsAdmin(BaseAdmin):
    list_display = ("courier_fee", "pickup_address", "updated_at")

    def has_add_permission(self, request):
        return not ShopSettings.objects.exists()


@admin.register(ShopProduct)
class ShopProductAdmin(BaseAdmin):
    list_display = ("name", "category", "lead_time_days", "active")
    list_filter = ("active", "category")
    list_editable = ("active",)
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ShopProductOptionInline]


@admin.register(ShopOrder)
class ShopOrderAdmin(BaseAdmin):
    list_display = ("id", "customer", "status", "payment_status", "total_amount", "delivery_method", "created_at")
    list_filter = ("status", "payment_status", "delivery_method")
    search_fields = ("customer__email", "recipient_name", "recipient_phone", "tracking_number")
    date_hierarchy = "created_at"
    raw_id_fields = ("customer",)
    readonly_fields = ("subtotal", "total_amount", "delivery_fee", "paid_amount", "payment_failure_reason")
    inlines = [ShopOrderItemInline, ShopOrderEventInline]


@admin.register(ShopOrderEvent)
class ShopOrderEventAdmin(ReadOnlyAdmin):
    list_display = ("order", "event", "actor", "created_at")
    list_filter = ("event",)
    search_fields = ("order__id", "event")


@admin.register(ShopProductOption)
class ShopProductOptionAdmin(BaseAdmin):
    list_display = ("product", "kind", "label", "price", "sort_order", "active")
    list_filter = ("kind", "active")
    search_fields = ("label", "product__name")
    raw_id_fields = ("product",)


@admin.register(ShopOrderItem)
class ShopOrderItemAdmin(ReadOnlyAdmin):
    list_display = ("order", "product_name", "option_label", "quantity", "unit_price")
    search_fields = ("product_name", "order__id")
    raw_id_fields = ("order", "product", "option")
