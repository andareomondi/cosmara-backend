import pytest


@pytest.mark.django_db
def test_customer_cannot_use_staff_routes(api, customer):
    api.force_authenticate(user=customer)
    assert api.get("/api/v1/staff/support/").status_code in (401, 403)
    assert api.get("/api/v1/staff/partners/applications/").status_code in (401, 403)


@pytest.mark.django_db
def test_support_form_stores_request_and_honeypot_stores_nothing(api):
    from apps.support.models import SupportRequest

    ok = api.post("/api/v1/support/", {"message": "Hello", "contact_email": "a@b.co"}, format="json")
    assert ok.status_code == 201
    trap = api.post("/api/v1/support/", {"message": "Spam", "website": "http://spam"}, format="json")
    assert trap.status_code == 201
    assert SupportRequest.objects.count() == 1


@pytest.mark.django_db
def test_wedding_request_is_created(api):
    from apps.weddings.models import WeddingEventRequest

    res = api.post("/api/v1/weddings/", {
        "name": "Wanjiku", "email": "w@example.com", "phone": "0700000000",
        "event_date": "2027-03-01", "event_type": "wedding", "guest_count": 120,
    }, format="json")
    assert res.status_code == 201
    assert WeddingEventRequest.objects.filter(email="w@example.com").exists()
