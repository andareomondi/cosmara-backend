from django.urls import path

from apps.tours import views

urlpatterns = [
    path("", views.StaffTourListCreateView.as_view()),
    path("<uuid:pk>/", views.StaffTourDetailView.as_view()),
    path("requests/", views.StaffTourRequestListView.as_view()),
    path("requests/<uuid:pk>/details/", views.StaffTourDetailsView.as_view()),
    path("requests/<uuid:pk>/status/", views.StaffTourStatusView.as_view()),
]
