from django.urls import path

from apps.tours import views

urlpatterns = [path("requests/", views.StaffTourRequestListView.as_view())]
