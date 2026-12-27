from django.urls import path

from apps.cars import staff_views

urlpatterns = [
    path("", staff_views.StaffCarListCreateView.as_view()),
    path("<uuid:pk>/", staff_views.StaffCarDetailView.as_view()),
]
