from datetime import timedelta

import pytest
from django.utils import timezone


@pytest.fixture
def rate(db):
    from apps.airport.models import AirportPickupRate

    return AirportPickupRate.objects.create(airport_code="NBO", airport_name="JKIA", destination="Nairobi CBD",
                                            fare_amount=2500)


@pytest.mark.django_db
def test_close_past_pickups_completes_accepted_and_cancels_unpaid(customer, rate):
    from apps.airport import services
    from apps.airport.models import AirportPickup

    past = timezone.now() - timedelta(days=2)
    accepted = AirportPickup.objects.create(customer=customer, rate=rate, airport_code="NBO", airport_name="JKIA",
                                            destination="CBD", fare_amount=2500, arrival_at=past,
                                            passenger_count=1, contact_phone="0700", status="accepted")
    unpaid = AirportPickup.objects.create(customer=customer, rate=rate, airport_code="NBO", airport_name="JKIA",
                                          destination="CBD", fare_amount=2500, arrival_at=past,
                                          passenger_count=1, contact_phone="0700", status="pending_payment")
    services.close_past_pickups()
    accepted.refresh_from_db()
    unpaid.refresh_from_db()
    assert accepted.status == "completed"
    assert unpaid.status == "cancelled"
    assert "payment was received" in unpaid.admin_notes


@pytest.mark.django_db
def test_partner_submit_rejects_incomplete_application(customer):
    from apps.core.exceptions import BusinessError
    from apps.partners import services
    from apps.partners.models import PartnerApplication

    app = PartnerApplication.objects.create(user=customer, car_count=1)
    with pytest.raises(BusinessError) as exc:
        services.submit(app)
    assert "first_name" in exc.value.fields


@pytest.mark.django_db
def test_partner_under_18_is_rejected(customer):
    from datetime import date

    from apps.core.exceptions import BusinessError
    from apps.partners import services
    from apps.partners.models import PartnerApplication

    app = PartnerApplication.objects.create(user=customer, first_name="A", last_name="B", phone="0700",
                                            email="a@b.co", date_of_birth=date(2015, 1, 1), car_count=1,
                                            agreed_to_review=True)
    with pytest.raises(BusinessError) as exc:
        services.submit(app)
    assert "date_of_birth" in exc.value.fields
