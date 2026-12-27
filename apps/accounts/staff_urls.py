from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("users/<uuid:user_id>/role/", views.UserRoleView.as_view()),
]
