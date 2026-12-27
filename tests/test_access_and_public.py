import pytest


@pytest.mark.django_db
def test_customer_cannot_use_staff_routes(api, customer):
    api.force_authenticate(user=customer)
    for path in ["/api/v1/staff/bookings/", "/api/v1/staff/users/", "/api/v1/staff/partners/applications/",
                 "/api/v1/staff/shop/orders/", "/api/v1/staff/support/", "/api/v1/staff/reviews/pending/"]:
        assert api.get(path).status_code in (401, 403), path


@pytest.mark.django_db
def test_anonymous_cannot_read_my_bookings(api):
    assert api.get("/api/v1/bookings/mine/").status_code in (401, 403)


@pytest.mark.django_db
def test_public_catalogue_is_open(api, make_car):
    make_car()
    assert api.get("/api/v1/cars/").status_code == 200
    assert api.get("/api/v1/tours/").status_code == 200
    assert api.get("/api/v1/shop/products/").status_code == 200
    assert api.get("/api/v1/gallery/").status_code == 200
    assert api.get("/api/v1/airport/rates/").status_code == 200


@pytest.mark.django_db
def test_swagger_docs_hidden_from_anonymous_and_open_to_staff(api, super_admin):
    assert api.get("/api/schema/").status_code in (401, 403)
    api.force_authenticate(user=super_admin)
    schema = api.get("/api/schema/")
    assert schema.status_code == 200
    assert api.get("/api/docs/").status_code == 200


@pytest.mark.django_db
def test_schema_documents_every_feature_group(api, super_admin):
    api.force_authenticate(user=super_admin)
    text = api.get("/api/schema/").content.decode()
    for group in ["/api/v1/auth/login/", "/api/v1/cars/", "/api/v1/bookings/", "/api/v1/payments/",
                  "/api/v1/airport/", "/api/v1/weddings/", "/api/v1/tours/", "/api/v1/shop/",
                  "/api/v1/partner/", "/api/v1/reviews/", "/api/v1/gallery/", "/api/v1/support/",
                  "/api/v1/contact/", "/api/v1/staff/bookings/",
                  "/api/v1/staff/shop/products/", "/api/v1/staff/partners/applications/"]:
        assert group in text, group


@pytest.mark.django_db
def test_contact_honeypot_stores_nothing(api):
    from apps.support.models import SupportRequest

    trap = api.post("/api/v1/contact/", {"name": "Bot", "email": "b@x.co", "subject": "Hi", "message": "hello there",
                                         "website": "http://spam"}, format="json")
    assert trap.status_code == 201
    assert SupportRequest.objects.count() == 0


@pytest.mark.django_db
def test_unverified_user_cannot_sign_in(api, make_user):
    user = make_user("new@example.com")
    user.email_verified_at = None
    user.save(update_fields=["email_verified_at"])
    res = api.post("/api/v1/auth/login/", {"email": "new@example.com", "password": "StrongPass!234"}, format="json")
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "email_not_verified"


@pytest.mark.django_db
def test_resend_verification_is_silent_for_unknown_email(api):
    res = api.post("/api/v1/auth/verify-email/resend/", {"email": "nobody@example.com"}, format="json")
    assert res.status_code == 200
