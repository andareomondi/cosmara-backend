"""Per-kind rules for payments: which record, what is due, who may pay, and what happens on each outcome.

Every payable kind goes through the same settlement code in services.py. Only these rules differ.
"""

from dataclasses import dataclass
from typing import Callable

from django.conf import settings


@dataclass(frozen=True)
class Adapter:
    model: Callable[[], type]
    due: Callable
    owner: Callable
    can_pay: Callable
    on_opened: Callable
    on_paid: Callable
    on_failed: Callable


def _booking_model():
    from apps.bookings.models import Booking

    return Booking


def _airport_model():
    from apps.airport.models import AirportPickup

    return AirportPickup


def _wedding_model():
    from apps.weddings.models import WeddingEventRequest

    return WeddingEventRequest


def _tour_model():
    from apps.tours.models import TourRequest

    return TourRequest


def _shop_model():
    from apps.shop.models import ShopOrder

    return ShopOrder


def _noop(*_args, **_kwargs):
    return None


def _booking_paid(obj, payment):
    from apps.bookings import services

    services.booking_paid(obj, payment)


def _booking_failed(obj, payment, reason):
    from apps.bookings import services

    services.booking_payment_failed(obj, payment, reason)


def _fee_paid(obj, payment):
    from apps.bookings import services

    services.fee_paid(obj, payment)


def _fee_failed(obj, payment, reason):
    from apps.bookings import services

    services.fee_failed(obj, payment, reason)


def _airport_paid(obj, payment):
    from apps.airport import services

    services.pickup_paid(obj, payment)


def _airport_failed(obj, payment, reason):
    from apps.airport import services

    services.pickup_payment_failed(obj, payment, reason)


def _wedding_opened(obj, payment):
    obj.payment_status = "pending"
    obj.payment_attempts += 1
    obj.save(update_fields=["payment_status", "payment_attempts", "updated_at"])


def _wedding_paid(obj, payment):
    from apps.weddings import services

    services.wedding_paid(obj, payment)


def _wedding_failed(obj, payment, reason):
    from apps.weddings import services

    services.wedding_failed(obj, payment, reason)


def _tour_opened(obj, payment):
    obj.payment_status = "pending"
    obj.payment_attempts += 1
    obj.save(update_fields=["payment_status", "payment_attempts", "updated_at"])


def _tour_paid(obj, payment):
    from apps.tours import services

    services.tour_paid(obj, payment)


def _tour_failed(obj, payment, reason):
    from apps.tours import services

    services.tour_failed(obj, payment, reason)


def _shop_opened(obj, payment):
    obj.payment_status = "pending"
    obj.save(update_fields=["payment_status", "updated_at"])


def _shop_paid(obj, payment):
    from apps.shop import services

    services.order_paid(obj, payment)


def _shop_failed(obj, payment, reason):
    from apps.shop import services

    services.order_payment_failed(obj, payment, reason)


def _is(*statuses):
    return lambda obj: obj.status in statuses


ADAPTERS = {
    "booking": Adapter(
        model=_booking_model, due=lambda b: b.total_price, owner=lambda b: b.customer_id,
        can_pay=lambda b: b.status in ("pending", "failed"), on_opened=_noop,
        on_paid=_booking_paid, on_failed=_booking_failed,
    ),
    "facilitator": Adapter(
        model=_booking_model, due=lambda b: b.additional_fee_amount or 0, owner=lambda b: None,
        can_pay=lambda b: b.status == "confirmed" and b.additional_fee_status in ("", "pending", "failed")
        and (b.additional_fee_amount or 0) > 0,
        on_opened=_noop, on_paid=_fee_paid, on_failed=_fee_failed,
    ),
    "airport": Adapter(
        model=_airport_model, due=lambda p: p.fare_amount, owner=lambda p: p.customer_id,
        can_pay=lambda p: p.status in ("pending_payment", "payment_failed"), on_opened=_noop,
        on_paid=_airport_paid, on_failed=_airport_failed,
    ),
    "wedding": Adapter(
        model=_wedding_model, due=lambda w: w.quote_amount, owner=lambda w: w.customer_id,
        can_pay=lambda w: w.status == "quoted" and w.payment_status in ("unpaid", "failed")
        and w.payment_attempts < settings.MAX_PAYMENT_ATTEMPTS,
        on_opened=_wedding_opened, on_paid=_wedding_paid, on_failed=_wedding_failed,
    ),
    "tour": Adapter(
        model=_tour_model, due=lambda t: t.final_amount, owner=lambda t: t.customer_id,
        can_pay=lambda t: t.status == "awaiting_payment" and t.payment_status in ("not_started", "failed")
        and t.payment_attempts < settings.MAX_PAYMENT_ATTEMPTS,
        on_opened=_tour_opened, on_paid=_tour_paid, on_failed=_tour_failed,
    ),
    "shop": Adapter(
        model=_shop_model, due=lambda o: o.total_amount, owner=lambda o: o.customer_id,
        can_pay=lambda o: o.payment_status in ("pending", "failed"), on_opened=_shop_opened,
        on_paid=_shop_paid, on_failed=_shop_failed,
    ),
}


def owner_matches(adapter, record, actor):
    owner = adapter.owner(record)
    return owner is not None and owner == actor.id

