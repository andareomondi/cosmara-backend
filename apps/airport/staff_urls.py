from django.urls import path

from apps.airport import views

urlpatterns = [
    path("", views.StaffPickupListView.as_view()),
    path("<uuid:pk>/status/", views.StaffPickupStatusView.as_view()),
    path("rates/", views.StaffRateListCreateView.as_view()),
    path("rates/<uuid:pk>/", views.StaffRateDetailView.as_view()),
]
