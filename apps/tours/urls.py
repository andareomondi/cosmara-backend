from django.urls import path

from apps.tours import views

urlpatterns = [
    path("", views.TourListView.as_view()),
    path("<slug:slug>/request/", views.TourRequestCreateView.as_view()),
]
