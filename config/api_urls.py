"""All API routes under /api/v1/. Each app owns its own urls module."""

from django.urls import include, path

urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("me/", include("apps.accounts.me_urls")),
    path("cars/", include("apps.cars.urls")),
    path("reviews/", include("apps.reviews.urls")),
    path("bookings/", include("apps.bookings.urls")),
    path("payments/", include("apps.payments.urls")),
    path("airport/", include("apps.airport.urls")),
    path("weddings/", include("apps.weddings.urls")),
    path("tours/", include("apps.tours.urls")),
    path("shop/", include("apps.shop.urls")),
    path("partner/", include("apps.partners.urls")),
    path("gallery/", include("apps.gallery.urls")),
    path("support/", include("apps.support.urls")),
    path("contact/", include("apps.support.contact_urls")),
    path("storage/", include("apps.storage.urls")),
    path("webhooks/", include("apps.payments.webhook_urls")),
    path("staff/", include("apps.core.staff_urls")),
]
