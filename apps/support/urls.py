from django.urls import path

from apps.support import views

urlpatterns = [path("contact/", views.ContactView.as_view())]
