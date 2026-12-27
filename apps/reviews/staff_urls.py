from django.urls import path

from apps.reviews import views

urlpatterns = [
    path("", views.StaffReviewListView.as_view()),
    path("<uuid:pk>/", views.StaffReviewModerateView.as_view()),
]
