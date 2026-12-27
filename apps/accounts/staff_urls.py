from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("", views.StaffUserListView.as_view()),
    path("<uuid:user_id>/role/", views.UserRoleView.as_view()),
]
