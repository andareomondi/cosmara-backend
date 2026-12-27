from django.urls import path

from apps.weddings import views

urlpatterns = [path("", views.WeddingCreateView.as_view())]
