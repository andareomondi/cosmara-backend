from django.urls import path

from apps.reviews import views

urlpatterns = [
    path("pending/", views.StaffPendingReviewsView.as_view()),
    path("<uuid:pk>/moderate/", views.StaffReviewModerateView.as_view()),
]
