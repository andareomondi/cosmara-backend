"""Staff routes under /api/v1/staff/. Each app owns its own staff_urls module."""

from django.urls import include, path

urlpatterns = [
    path("bookings/", include("apps.bookings.staff_urls")),
    path("cars/", include("apps.cars.staff_urls")),
    path("reviews/", include("apps.reviews.staff_urls")),
    path("gallery/", include("apps.gallery.staff_urls")),
    path("users/", include("apps.accounts.staff_urls")),
    path("partners/", include("apps.partners.staff_urls")),
    path("airport/", include("apps.airport.staff_urls")),
    path("weddings/", include("apps.weddings.staff_urls")),
    path("tours/", include("apps.tours.staff_urls")),
    path("shop/", include("apps.shop.staff_urls")),
    path("support/", include("apps.support.staff_urls")),
]
