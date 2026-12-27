import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.shop.models import (
    ShopOrder,
    ShopOrderEvent,
    ShopOrderItem,
    ShopProductOption,
    ShopSettings,
)

MAX_QUANTITY = 10
MAX_DISTINCT_ITEMS = 30
RETURN_WINDOW_DAYS = 7
STEP_LABELS = {"being_made": "Being made", "packed": "Packed", "dispatched": "Dispatched",
               "delivered": "Delivered or collected"}


def _log(order, event, actor=None):
    ShopOrderEvent.objects.create(order=order, event=event[:200], actor=actor)


def _notify(order, subject, message, key):
    notify_parties(key=key, event=subject, subject=subject, message=message,
                   facts=[("Order", str(order.id)[:8].upper()), ("Total", f"KES {order.total_amount:,}"),
                          ("Status", STEP_LABELS.get(order.status, order.status))],
                   customer={"name": order.recipient_name, "email": order.customer.email,
                             "phone": order.recipient_phone})


def load_cart_lines(option_ids):
    """Public read: the current price and availability of the options in a cart."""
    ids = []
    for raw in option_ids:
        if re.fullmatch(r"[0-9a-fA-F-]{36}", str(raw)) and str(raw) not in ids:
            ids.append(str(raw))
    ids = ids[:MAX_DISTINCT_ITEMS]
    return list(ShopProductOption.objects.select_related("product").filter(pk__in=ids, active=True,
                                                                           product__active=True))


def place_order(user, lines, recipient_name, recipient_phone, delivery_method, delivery_town="",
                delivery_address=""):
    """lines: [{"option_id": uuid, "quantity": int}]. Prices come from the database, never from the client."""
    if not lines:
        raise BusinessError("Your basket is empty.", code="empty_basket")
    merged = {}
    for line in lines:
        qty = int(line["quantity"])
        if not 1 <= qty <= MAX_QUANTITY:
            raise BusinessError(f"Quantity must be between 1 and {MAX_QUANTITY}.", code="invalid_quantity")
        key = str(line["option_id"])
        merged[key] = min(MAX_QUANTITY, merged.get(key, 0) + qty)
    if len(merged) > MAX_DISTINCT_ITEMS:
        raise BusinessError(f"A basket can hold up to {MAX_DISTINCT_ITEMS} different items.", code="too_many_items")
    options = {str(o.pk): o for o in ShopProductOption.objects.select_related("product")
               .filter(pk__in=list(merged), active=True, product__active=True)}
    if len(options) != len(merged):
        raise BusinessError("Some items in your basket are no longer available.", code="items_unavailable")

    name = recipient_name.strip()
    phone = re.sub(r"\s", "", recipient_phone)
    if len(name) < 2 or len(name) > 120:
        raise BusinessError("Enter the recipient's name.", code="invalid_name")
    if len(re.sub(r"\D", "", phone)) < 9:
        raise BusinessError("Enter a valid phone number.", code="invalid_phone")
    if delivery_method not in ("pickup", "courier"):
        raise BusinessError("Choose pickup or courier.", code="invalid_delivery")
    if delivery_method == "courier" and (not delivery_town.strip() or not delivery_address.strip()):
        raise BusinessError("Courier delivery needs a town and an address.", code="address_required")

    fee = ShopSettings.load().courier_fee if delivery_method == "courier" else 0
    subtotal = 0
    lead = 1
    prepared = []
    for key, qty in merged.items():
        option = options[key]
        unit = option.price
        subtotal += unit * qty
        lead = max(lead, option.product.lead_time_days)
        prepared.append((option, qty, unit))

    with transaction.atomic():
        order = ShopOrder.objects.create(
            customer=user, delivery_method=delivery_method, delivery_fee=fee, subtotal=subtotal,
            total_amount=subtotal + fee, recipient_name=name, recipient_phone=phone,
            delivery_town=delivery_town.strip(), delivery_address=delivery_address.strip(),
            lead_time_days=lead,
        )
        for option, qty, unit in prepared:
            ShopOrderItem.objects.create(order=order, product=option.product, option=option,
                                         product_name=option.product.name, option_label=option.label,
                                         quantity=qty, unit_price=unit)
        _log(order, "Order placed. Waiting for payment.", user)
        record("shop.order_created", "shop_order", order.id, actor=user)
    _notify(order, "We received your order", "Your order is awaiting payment.", f"shop-created:{order.id}")
    return order


def request_return(user, order, reason):
    reason = (reason or "").strip()
    if len(reason) < 10 or len(reason) > 1000:
        raise BusinessError("Describe the problem in 10 to 1000 characters.", code="invalid_reason")
    if order.payment_status != "paid":
        raise BusinessError("Only paid orders can be returned.", code="not_paid")
    if order.status != "delivered" or not order.delivered_at:
        raise BusinessError("A return can only be requested after delivery.", code="not_delivered")
    if order.return_requested_at:
        raise BusinessError("A return is already open for this order.", code="return_open")
    if timezone.now() - order.delivered_at > timedelta(days=RETURN_WINDOW_DAYS):
        raise BusinessError(f"Returns are accepted within {RETURN_WINDOW_DAYS} days of delivery.",
                            code="return_window_closed")
    order.return_requested_at = timezone.now()
    order.return_reason = reason
    order.save(update_fields=["return_requested_at", "return_reason", "updated_at"])
    _log(order, "Return requested by customer.", user)
    _notify(order, "Return request received", "We have received your return request.",
            f"shop-return-requested:{order.id}")
    return order


def staff_advance(actor, order, status, tracking_number=""):
    if order.payment_status != "paid":
        raise BusinessError("Wait for payment before moving this order.", code="not_paid")
    if status not in ShopOrder.STEPS:
        raise BusinessError("Choose a valid order step.", code="invalid_step")
    current = ShopOrder.STEPS.index(order.status) if order.status in ShopOrder.STEPS else -1
    target = ShopOrder.STEPS.index(status)
    if target < current:
        raise BusinessError("Orders only move forward.", code="invalid_transition")
    if target == current:
        return order
    if order.delivery_method == "courier" and status == "dispatched" and not tracking_number.strip():
        raise BusinessError("Enter a tracking number before dispatching.", code="tracking_required")
    with transaction.atomic():
        order = ShopOrder.objects.select_for_update().get(pk=order.pk)
        order.status = status
        if tracking_number.strip():
            order.tracking_number = tracking_number.strip()[:60]
        if status == "delivered":
            order.delivered_at = timezone.now()
        order.save()
        label = f"Moved to: {STEP_LABELS[status]}"
        if order.tracking_number:
            label += f" (tracking {order.tracking_number})"
        _log(order, label, actor)
        record("shop.status_changed", "shop_order", order.id, actor=actor, status=status)
    _notify(order, f"Your order is {STEP_LABELS[status].lower()}",
            f"Your order is now {STEP_LABELS[status].lower()}.", f"shop-status:{order.id}:{status}")
    return order


def resolve_return(actor, order, resolution):
    if not order.return_requested_at:
        raise BusinessError("No return has been requested for this order.", code="no_return")
    if order.return_closed_at:
        raise BusinessError("This return is already closed.", code="return_closed")
    order.return_resolution = resolution
    order.return_closed_at = timezone.now()
    order.save(update_fields=["return_resolution", "return_closed_at", "updated_at"])
    _log(order, f"Return resolved: {resolution}. Refunds are handled manually.", actor)
    _notify(order, "Update on your return request", f"Your return request has been resolved: {resolution}.",
            f"shop-return-resolved:{order.id}")
    return order


def order_paid(order, payment):
    with transaction.atomic():
        order = ShopOrder.objects.select_for_update().get(pk=order.pk)
        if order.payment_status == "paid":
            return
        order.payment_status = "paid"
        order.paid_amount = int(payment.amount)
        order.payment_failure_reason = ""
        order.save()
        _log(order, "Payment received.")


def order_payment_failed(order, payment, reason):
    ShopOrder.objects.filter(pk=order.pk).exclude(payment_status="paid").update(
        payment_status="failed", payment_failure_reason=reason[:500])
