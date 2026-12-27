from django.urls import path

from apps.cars import views

urlpatterns = [
    path("", views.StaffCarListCreateView.as_view()),
    path("<uuid:pk>/", views.StaffCarDetailView.as_view()),
    path("<uuid:pk>/availability/", views.StaffCarAvailabilityView.as_view()),
]
