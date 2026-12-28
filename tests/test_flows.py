from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessError


@pytest.mark.django_db
def test_partner_application_submit_then_approve_lists_car(make_user, super_admin, make_car, monkeypatch):
    from apps.partners import services as partner
    from apps.partners.models import PartnerCarSubmission
    from apps.storage.backends import backend

    applicant = make_user("partner@example.com")
    partner.save_personal(applicant, "Jane", "Doe", timezone.localdate().replace(year=1990), "0711000000", 1)
    car = PartnerCarSubmission.objects.create(
        application=partner.open_draft(applicant), position=1, manufacturer="Subaru", model="Forester",
        year=2020, type="suv", transmission="automatic", fuel="petrol", seats=5, payout_per_day=Decimal("3000"),
        images=[f"partner-private/{i}.jpg" for i in range(5)])
    for key in car.images:
        backend().upload(key, "image/jpeg", 1000)
    app = partner.submit(applicant, True)
    assert app.status == "submitted"
    app, listed = partner.approve(super_admin, app, {})
    assert app.status == "approved"
    assert len(listed) == 1
    car.refresh_from_db()
    assert car.approved_car.partner == applicant
    assert car.approved_car.images and all(url.startswith("memory://public/cars/") for url in car.approved_car.images)


@pytest.mark.django_db
def test_partner_under_18_cannot_save_personal_details(make_user):
    from apps.partners import services as partner

    user = make_user("kid@example.com")
    with pytest.raises(BusinessError):
        partner.save_personal(user, "A", "B", timezone.localdate().replace(year=2015), "0700", 1)


@pytest.mark.django_db
def test_review_rating_recalculated_on_approval(customer, make_car, make_user, super_admin, window, monkeypatch):
    from apps.bookings import services as bookings
    from apps.bookings.models import Booking
    from apps.reviews import services as reviews

    car = make_car()
    booking = bookings.create_booking(customer, car.pk, *window, "A", "B")
    Booking.objects.filter(pk=booking.pk).update(status="completed")
    booking.refresh_from_db()
    review = reviews.submit_review(customer, booking, 4, "Smooth ride, great service overall.")
    reviews.moderate(super_admin, review, "approved")
    car.refresh_from_db()
    assert car.rating == Decimal("4.0")
    assert car.reviews == 1


@pytest.mark.django_db
def test_shop_order_prices_from_database_and_moves_forward_only(customer, super_admin, monkeypatch):
    from apps.shop import services as shop
    from apps.shop.models import ShopOrder, ShopProduct, ShopProductOption, ShopSettings

    product = ShopProduct.objects.create(slug="tee", name="Tee", active=True, lead_time_days=3)
    option = ShopProductOption.objects.create(product=product, kind="size", label="M", price=1500, active=True)
    ShopSettings.load()
    order = shop.place_order(customer, [{"option_id": option.pk, "quantity": 2}], "Ada Kamau", "0700000000",
                             "courier", "Nairobi", "Westlands")
    assert order.subtotal == 3000
    assert order.total_amount == 3000 + ShopSettings.load().courier_fee
    ShopOrder.objects.filter(pk=order.pk).update(payment_status="paid")
    order.refresh_from_db()
    with pytest.raises(BusinessError):
        shop.staff_advance(super_admin, order, "dispatched", "")  # tracking needed for courier
    order = shop.staff_advance(super_admin, order, "packed")
    with pytest.raises(BusinessError):
        shop.staff_advance(super_admin, order, "being_made")


@pytest.mark.django_db
def test_tour_request_needs_future_date_and_owner_pays(customer, make_user, super_admin):
    from apps.tours import services as tours
    from apps.tours.models import Tour

    Tour.objects.create(slug="mara", title="Mara", location="Narok", duration="2 days", category="Safari",
                        description="Game drives.", highlights=["Lions"], image_url="https://x.test/a.jpg",
                        image_alt="Savannah", color_palette=["#112233", "#445566", "#778899"], mood="Wild")
    with pytest.raises(BusinessError):
        tours.create_request(customer, "mara", contact_name="Ada", contact_email="a@x.co", contact_phone="0700000000",
                             travel_date=timezone.localdate(), group_size=2, customer_notes="")
    req = tours.create_request(customer, "mara", contact_name="Ada", contact_email="a@x.co",
                               contact_phone="0700000000", travel_date=timezone.localdate() + timedelta(days=9),
                               group_size=2, customer_notes="")
    assert req.status == "new"
    with pytest.raises(BusinessError):
        tours.staff_update_details(super_admin, req, "Short", "", 1000, True)  # itinerary too short


@pytest.mark.django_db
def test_wedding_quote_then_contact_rules(customer, super_admin, make_car):
    from apps.weddings import services as weddings

    req = weddings.create_request(customer, contact_name="Wanjiku", contact_email="w@x.co",
                                  contact_phone="0700000000", event_date=timezone.localdate() + timedelta(days=60),
                                  budget_min=50000, budget_max=90000, car_count=3,
                                  preferred_car_types=["Luxury SUV"], color_scheme="Ivory and gold",
                                  sample_car_ids=[], venue="Nairobi", notes="")
    with pytest.raises(BusinessError):
        weddings.save_quote(super_admin, req, 60000, "", None)  # quote only after contact
    req = weddings.mark_contacted(super_admin, req, "whatsapp", "called")
    req = weddings.save_quote(super_admin, req, 60000, "Includes decor", None)
    assert req.status == "quoted" and req.quote_amount == 60000


@pytest.mark.django_db
def test_airport_pickup_paid_then_staff_moves(customer, super_admin, monkeypatch):
    from apps.airport import services as airport
    from apps.airport.models import AirportPickup, AirportPickupRate

    rate = AirportPickupRate.objects.create(airport_code="NBO", airport_name="JKIA", destination="CBD",
                                            fare_amount=2500)
    pickup = airport.create_pickup(customer, rate.pk, timezone.now() + timedelta(days=2), 2, "0700000000",
                                   "kq 100", 1, "")
    assert pickup.flight_number == "KQ100"
    AirportPickup.objects.filter(pk=pickup.pk).update(payment_status="paid")
    pickup.refresh_from_db()
    with pytest.raises(BusinessError):
        airport.staff_set_status(super_admin, pickup, "accepted")  # payment flag set but status must be requested
    AirportPickup.objects.filter(pk=pickup.pk).update(status="requested")
    pickup.refresh_from_db()
    assert airport.staff_set_status(super_admin, pickup, "accepted").status == "accepted"


@pytest.mark.django_db
def test_public_shop_settings_and_cart_lines(api):
    res = api.get("/api/v1/shop/settings/")
    assert res.status_code == 200
    assert "courier_fee" in res.json()
