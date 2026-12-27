from django.urls import path

from apps.support import views

urlpatterns = [path("", views.ContactView.as_view())]
