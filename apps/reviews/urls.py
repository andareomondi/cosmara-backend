from django.urls import path

from apps.reviews import views

urlpatterns = [
    path("recent/", views.RecentReviewsView.as_view()),
    path("car/<uuid:car_id>/", views.CarReviewsView.as_view()),
    path("", views.ReviewCreateView.as_view()),
    path("reviewable/", views.ReviewableBookingsView.as_view()),
]
