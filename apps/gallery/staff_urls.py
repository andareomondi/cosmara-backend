from django.urls import path

from apps.gallery import views

urlpatterns = [
    path("", views.StaffGalleryListCreateView.as_view()),
    path("<uuid:pk>/", views.StaffGalleryDetailView.as_view()),
]
