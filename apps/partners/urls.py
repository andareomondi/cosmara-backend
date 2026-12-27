from django.urls import path

from apps.partners import views

urlpatterns = [
    path("application/", views.MyApplicationView.as_view()),
    path("application/cars/", views.MyApplicationCarsView.as_view()),
    path("application/cars/<uuid:car_id>/photos/", views.MyApplicationCarPhotoView.as_view()),
    path("application/submit/", views.MyApplicationSubmitView.as_view()),
    path("cars/", views.PartnerCarsView.as_view()),
    path("bookings/", views.PartnerBookingsView.as_view()),
]
