from django.urls import path

from apps.weddings import views

urlpatterns = [
    path("", views.WeddingCreateView.as_view()),
    path("mine/", views.MyWeddingsView.as_view()),
    path("<uuid:pk>/cancel/", views.MyWeddingCancelView.as_view()),
    path("<uuid:pk>/pay/", views.WeddingPayView.as_view()),
]
