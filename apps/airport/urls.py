from django.urls import path

from apps.airport import views

urlpatterns = [
    path("rates/", views.RateListView.as_view()),
    path("mine/", views.MyPickupsView.as_view()),
    path("", views.PickupCreateView.as_view()),
    path("<uuid:pk>/pay/", views.PickupPayView.as_view()),
    path("<uuid:pk>/cancel/", views.PickupCancelView.as_view()),
]
