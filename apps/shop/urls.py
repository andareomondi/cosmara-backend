from django.urls import path

from apps.shop import views

urlpatterns = [
    path("products/", views.ProductListView.as_view()),
    path("orders/", views.OrderCreateView.as_view()),
]
