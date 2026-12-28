from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.bookings import services
from apps.bookings.models import Booking
from apps.core.exceptions import BusinessError
from apps.core.money import late_return_fee


@pytest.mark.django_db
def test_booking_price_is_server_side_and_prevents_overlap(customer, make_car, window):
    car = make_car(price=5000)
    pickup, ret = window
    booking = services.create_booking(customer, car.pk, pickup, ret, "JKIA", "JKIA")
    assert booking.days == 2
    assert booking.total_price == Decimal("10000")
    with pytest.raises(BusinessError) as exc:
        services.create_booking(customer, car.pk, pickup + timedelta(hours=1), ret + timedelta(hours=1),
                                "JKIA", "JKIA")
    assert exc.value.detail and exc.value.get_codes() == "car_booked"


@pytest.mark.django_db
def test_admin_transitions_are_enforced(customer, make_car, window, super_admin):
    car = make_car()
    booking = services.create_booking(customer, car.pk, *window, "A", "B")
    with pytest.raises(BusinessError):
        services.staff_set_status(super_admin, booking, "completed")  # must be confirmed first
    booking = services.staff_set_status(super_admin, booking, "confirmed")
    booking = services.staff_set_status(super_admin, booking, "completed")
    with pytest.raises(BusinessError):
        services.staff_set_status(super_admin, booking, "confirmed")  # completed is terminal


@pytest.mark.django_db
def test_cancel_then_restore_checks_availability(customer, make_car, window):
    car = make_car()
    booking = services.create_booking(customer, car.pk, *window, "A", "B")
    booking = services.customer_cancel(customer, booking)
    assert booking.status == "cancelled"
    rebook = services.create_booking(customer, car.pk, *window, "A", "B")  # slot is free again
    with pytest.raises(BusinessError):
        services.customer_restore(customer, booking, "pending")
    rebook.status = "cancelled"
    rebook.save()
    assert services.customer_restore(customer, booking, "pending").status == "pending"


@pytest.mark.django_db
def test_late_fee_uses_nairobi_days_and_free_return_day():
    from zoneinfo import ZoneInfo

    nairobi = ZoneInfo("Africa/Nairobi")
    from datetime import datetime

    ret = datetime(2027, 1, 10, 18, 0, tzinfo=nairobi)
    assert late_return_fee(ret, 5000, now=datetime(2027, 1, 10, 23, 0, tzinfo=nairobi)) == (0, 0)
    days, fee = late_return_fee(ret, 5000, now=datetime(2027, 1, 12, 8, 0, tzinfo=nairobi))
    assert days == 2 and fee == 15000


@pytest.mark.django_db
def test_return_blocked_while_fee_due_then_completes(customer, make_car, window, super_admin, monkeypatch):
    car = make_car(price=1000)
    booking = services.create_booking(customer, car.pk, *window, "A", "B")
    booking = services.staff_set_status(super_admin, booking, "confirmed")
    monkeypatch.setattr(services, "fee_for_return", lambda b: (0, 0))
    with pytest.raises(BusinessError):
        services.process_return(super_admin, booking, "scratch", 500)  # damage fee is still due
    done = services.process_return(super_admin, booking, "ok", 0)
    assert done.status == "completed"
    car.refresh_from_db()
    assert car.available is True


@pytest.mark.django_db
def test_expiry_only_touches_pay_now_bookings_past_the_window(customer, make_car, window):
    car = make_car()
    booking = services.create_booking(customer, car.pk, *window, "A", "B")
    Booking.objects.filter(pk=booking.pk).update(created_at=timezone.now() - timedelta(minutes=45))
    assert services.expire_unpaid_bookings() == 1
    booking.refresh_from_db()
    assert booking.status == "failed"
    assert booking.payment_failure_reason == "Payment was never received."


@pytest.mark.django_db
def test_admin_created_booking_waits_for_payment(customer, make_car, window, super_admin, fake_paystack):
    from apps.payments import services as payments

    car = make_car()
    booking = services.admin_create_booking(super_admin, car, customer, *window, "A", "B", Decimal("10000"))
    assert booking.status == "pending"
    assert booking.pay_now is True
    state = payments.initiate(super_admin, "booking", booking.pk)
    assert state["authorization_url"].startswith("https://paystack.test/")
    assert fake_paystack["initialize"][-1]["amount"] == Decimal("10000")
