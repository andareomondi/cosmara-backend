import secrets

from django.db import transaction

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.shop.models import ShopOrder, ShopOrderEvent, ShopOrderItem, ShopSettings

FORWARD = {"being_made": "packed", "packed": "dispatched", "dispatched": "delivered"}
RETURN_STATUSES = {"refund", "exchange", "declined"}


def _reference():
    return "CS" + secrets.token_hex(4).upper()


def create_order(lines, name, email, phone, delivery_address, customer=None):
    """lines: list of dicts with product, option (or None), quantity."""
    if not lines:
        raise BusinessError("Your basket is empty.", code="empty_basket")
    settings_row = ShopSettings.load()
    with transaction.atomic():
        subtotal = 0
        built = []
        for line in lines:
            product = line["product"]
            option = line.get("option")
            if option is not None and not option.in_stock:
                raise BusinessError(f"{option.label} is out of stock.", code="out_of_stock")
            unit = product.base_price + (option.price_delta if option else 0)
            qty = line["quantity"]
            subtotal += unit * qty
            built.append((product, option, unit, qty))
        courier = settings_row.courier_fee
        order = ShopOrder.objects.create(
            customer=customer, reference=_reference(), name=name, email=email, phone=phone,
            delivery_address=delivery_address, subtotal=subtotal, courier_fee=courier,
            total=subtotal + courier,
        )
        for product, option, unit, qty in built:
            ShopOrderItem.objects.create(order=order, product=product, product_name=product.name,
                                         option_label=option.label if option else "",
                                         unit_price=unit, quantity=qty)
        ShopOrderEvent.objects.create(order=order, status="being_made", note="Order placed")
        record("shop.order_created", "shop_order", order.id)
    notify_parties(
        key=f"shop:{order.id}:created", event="New shop order", subject=f"New order {order.reference}",
        message="A new shop order has been placed.",
        facts=[("Reference", order.reference), ("Total", f"KES {order.total:,}")],
        customer={"name": name, "email": email, "phone": phone},
    )
    return order


def staff_advance(actor, order, new_status, note=""):
    if new_status not in RETURN_STATUSES and FORWARD.get(order.status) != new_status:
        raise BusinessError(f"An order that is {order.status} cannot move to {new_status}.", code="invalid_transition")
    with transaction.atomic():
        order = ShopOrder.objects.select_for_update().get(pk=order.pk)
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
        ShopOrderEvent.objects.create(order=order, status=new_status, note=note[:300], actor=actor)
        record("shop.status_changed", "shop_order", order.id, actor=actor, status=new_status)
    notify_parties(
        key=f"shop:{order.id}:status:{new_status}", event=f"Order {new_status}",
        subject=f"Order {order.reference} is {new_status.replace('_', ' ')}",
        message=f"Your order is now {new_status.replace('_', ' ')}.",
        facts=[("Reference", order.reference), ("Status", new_status)],
        customer={"name": order.name, "email": order.email, "phone": order.phone},
    )
    return order


def request_return(order, kind):
    if kind not in RETURN_STATUSES:
        raise BusinessError("Unknown return type.", code="invalid_return")
    order.return_status = kind
    order.save(update_fields=["return_status", "updated_at"])
    record("shop.return_requested", "shop_order", order.id, kind=kind)
    return order
