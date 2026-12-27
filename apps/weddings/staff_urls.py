from django.urls import path

from apps.weddings import views

urlpatterns = [path("", views.StaffWeddingListView.as_view())]
