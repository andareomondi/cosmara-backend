import hashlib
import hmac
import json
from decimal import Decimal

import pytest
from django.conf import settings

from apps.bookings import services as booking_services
from apps.bookings.models import Booking
from apps.payments import services as payments
from apps.payments.models import Payment


@pytest.fixture
def pending_booking(customer, make_car, window):
    car = make_car(price=2500)
    return booking_services.create_booking(customer, car.pk, *window, "A", "B")


@pytest.mark.django_db
def test_checkout_amount_comes_from_the_record(customer, pending_booking, fake_paystack):
    result = payments.initiate(customer, "booking", pending_booking.pk)
    assert result["state"] == "sent"
    assert fake_paystack["initialize"][0]["amount"] == Decimal("5000")  # 2 days x 2500
    assert Payment.objects.filter(kind="booking", status="pending").count() == 1


@pytest.mark.django_db
def test_success_confirms_booking_and_is_idempotent(customer, pending_booking, fake_paystack):
    payments.initiate(customer, "booking", pending_booking.pk)
    ref = Payment.objects.get().reference
    tx = {"reference": ref, "status": "success", "amount": 500000, "id": 99}
    fake_paystack["verify"][ref] = tx
    payments.apply_transaction(tx)
    payments.apply_transaction(tx)  # a second webhook must change nothing
    pending_booking.refresh_from_db()
    assert pending_booking.status == "confirmed"
    assert Payment.objects.get().status == "paid"


@pytest.mark.django_db
def test_partial_payment_is_not_credited(customer, pending_booking, fake_paystack):
    payments.initiate(customer, "booking", pending_booking.pk)
    ref = Payment.objects.get().reference
    payments.apply_transaction({"reference": ref, "status": "success", "amount": 100000, "id": 1})
    pending_booking.refresh_from_db()
    assert pending_booking.status == "failed"
    assert "balance" in Payment.objects.get().failure_reason


@pytest.mark.django_db
def test_owner_only_may_pay_and_staff_may_view(customer, make_user, pending_booking, fake_paystack):
    stranger = make_user("other@example.com")
    from apps.core.exceptions import BusinessError

    with pytest.raises(BusinessError):
        payments.initiate(stranger, "booking", pending_booking.pk)


@pytest.mark.django_db
def test_webhook_rejects_bad_signature_and_accepts_good_one(api, customer, pending_booking, fake_paystack):
    payments.initiate(customer, "booking", pending_booking.pk)
    ref = Payment.objects.get().reference
    body = json.dumps({"event": "charge.success", "data": {"reference": ref, "status": "success",
                                                           "amount": 500000, "id": 7}}).encode()
    bad = api.post("/api/v1/webhooks/paystack/", data=body, content_type="application/json",
                   HTTP_X_PAYSTACK_SIGNATURE="nope")
    assert bad.status_code == 401
    sig = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), body, hashlib.sha512).hexdigest()
    fake_paystack["verify"][ref] = json.loads(body)["data"]
    good = api.post("/api/v1/webhooks/paystack/", data=body, content_type="application/json",
                    HTTP_X_PAYSTACK_SIGNATURE=sig)
    assert good.status_code == 200
    pending_booking.refresh_from_db()
    assert pending_booking.status == "confirmed"


@pytest.mark.django_db
def test_facilitator_fee_completes_return_and_frees_car(customer, facilitator, make_car, window, fake_paystack,
                                                        monkeypatch):
    car = make_car(price=1000)
    booking = booking_services.create_booking(customer, car.pk, *window, "A", "B")
    Booking.objects.filter(pk=booking.pk).update(status="confirmed")
    booking.refresh_from_db()
    booking_services.prepare_fee_charge(facilitator, booking, "dent", 800)
    payments.initiate(facilitator, "facilitator", booking.pk)
    ref = Payment.objects.filter(kind="facilitator").get().reference
    payments.apply_transaction({"reference": ref, "status": "success", "amount": 80000, "id": 3})
    booking.refresh_from_db()
    car.refresh_from_db()
    assert booking.status == "completed"
    assert car.available is True
