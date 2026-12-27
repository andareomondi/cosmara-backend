from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def make_user(db):
    from apps.accounts.models import User

    def _make(email, role="customer", full_name="Ada Kamau", phone="0700000000", is_staff=False):
        return User.objects.create_user(email=email, password="StrongPass!234", full_name=full_name,
                                        phone=phone, role=role, is_staff=is_staff)

    return _make


@pytest.fixture
def customer(make_user):
    return make_user("customer@example.com")


@pytest.fixture
def facilitator(make_user):
    return make_user("facilitator@example.com", role="facilitator")


@pytest.fixture
def super_admin(make_user):
    return make_user("admin@example.com", role="super_admin", is_staff=True)


@pytest.fixture
def make_car(db):
    from apps.cars.models import Car

    def _make(name="Toyota", model="Prado", price=5000, partner=None, payout=None):
        return Car.objects.create(name=name, model=model, year=2022, price=Decimal(price), seats=7,
                                  transmission="automatic", fuel="diesel", type="suv", partner=partner,
                                  partner_payout_per_day=payout)

    return _make


@pytest.fixture
def window():
    start = timezone.now() + timedelta(days=3)
    return start, start + timedelta(days=2)


@pytest.fixture
def fake_paystack(monkeypatch):
    """Replace the Paystack network calls with an in-memory fake."""
    from apps.payments import providers

    calls = {"initialize": [], "verify": {}}

    def initialize(email, amount_kes, reference, callback_url, metadata):
        calls["initialize"].append({"email": email, "amount": amount_kes, "reference": reference})
        return f"https://paystack.test/checkout/{reference}", f"code-{reference}"

    def verify(reference):
        return calls["verify"].get(reference, {"status": "pending", "reference": reference, "amount": 0})

    monkeypatch.setattr(providers, "initialize", initialize)
    monkeypatch.setattr(providers, "verify", verify)
    return calls
