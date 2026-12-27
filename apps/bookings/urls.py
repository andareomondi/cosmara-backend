from django.urls import path

from apps.bookings import views

urlpatterns = [
    path("mine/", views.MyBookingsView.as_view()),
    path("", views.BookingCreateView.as_view()),
    path("<uuid:pk>/", views.BookingDetailView.as_view()),
    path("<uuid:pk>/pay/", views.BookingPayView.as_view()),
    path("<uuid:pk>/cancel/", views.BookingCancelView.as_view()),
    path("<uuid:pk>/restore/", views.BookingRestoreView.as_view()),
]
