from django.urls import path

from apps.bookings import staff_views

urlpatterns = [
    path("", staff_views.StaffBookingListView.as_view()),
    path("<uuid:pk>/", staff_views.StaffBookingStatusView.as_view()),
]
