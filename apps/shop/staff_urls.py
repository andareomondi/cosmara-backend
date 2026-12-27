from django.urls import path

from apps.shop import views

urlpatterns = [
    path("orders/", views.StaffOrderListView.as_view()),
    path("orders/<uuid:pk>/status/", views.StaffOrderStatusView.as_view()),
]
