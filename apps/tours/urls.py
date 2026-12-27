from django.urls import path

from apps.tours import views

urlpatterns = [
    path("", views.TourListView.as_view()),
    path("mine/", views.MyTourRequestsView.as_view()),
    path("<slug:slug>/request/", views.TourRequestCreateView.as_view()),
    path("requests/<uuid:pk>/pay/", views.TourPayView.as_view()),
]
