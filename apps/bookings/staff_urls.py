from django.urls import path

from apps.bookings import views

urlpatterns = [
    path("", views.StaffBookingListView.as_view()),
    path("create/", views.StaffAdminBookingCreateView.as_view()),
    path("<uuid:pk>/", views.StaffBookingDetailView.as_view()),
    path("<uuid:pk>/status/", views.StaffBookingStatusView.as_view()),
    path("<uuid:pk>/return-fee/", views.StaffReturnFeeQuoteView.as_view()),
    path("<uuid:pk>/return/", views.StaffProcessReturnView.as_view()),
    path("<uuid:pk>/return/charge/", views.StaffChargeReturnFeeView.as_view()),
]
