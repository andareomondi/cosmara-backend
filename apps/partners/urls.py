from django.urls import path

from apps.partners import views

urlpatterns = [
    path("application/", views.MyApplicationView.as_view()),
    path("application/personal/", views.MyPersonalView.as_view()),
    path("application/cars/<int:position>/", views.MyCarView.as_view()),
    path("application/cars/<int:position>/photos/presign/", views.MyCarPhotoPresignView.as_view()),
    path("application/cars/<int:position>/photos/", views.MyCarPhotosView.as_view()),
    path("application/step/<int:step>/", views.MyStepView.as_view()),
    path("application/submit/", views.MySubmitView.as_view()),
    path("cars/", views.PartnerCarsView.as_view()),
    path("bookings/", views.PartnerBookingsView.as_view()),
]
