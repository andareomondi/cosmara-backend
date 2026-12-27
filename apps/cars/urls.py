from django.urls import path

from apps.cars import views

urlpatterns = [
    path("", views.CarListView.as_view()),
    path("<uuid:pk>/", views.CarDetailView.as_view()),
    path("<uuid:pk>/availability/", views.CarAvailabilityView.as_view()),
]
