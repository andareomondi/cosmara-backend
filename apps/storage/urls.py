from django.urls import path

from apps.storage import views

urlpatterns = [
    path("presign/", views.StaffPresignView.as_view()),
    path("confirm/", views.StaffConfirmUploadView.as_view()),
    path("delete/", views.StaffDeleteUploadsView.as_view()),
]
