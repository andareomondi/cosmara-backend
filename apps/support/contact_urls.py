from django.urls import path

from apps.support import views

urlpatterns = [path("", views.SupportCreateView.as_view())]
