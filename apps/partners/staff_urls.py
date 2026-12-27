from django.urls import path

from apps.partners import views

urlpatterns = [
    path("applications/", views.StaffApplicationListView.as_view()),
    path("applications/<uuid:pk>/approve/", views.StaffApplicationApproveView.as_view()),
    path("applications/<uuid:pk>/reject/", views.StaffApplicationRejectView.as_view()),
]
