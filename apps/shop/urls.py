from django.urls import path

from apps.shop import views

urlpatterns = [
    path("settings/", views.PublicSettingsView.as_view()),
    path("products/", views.ProductListView.as_view()),
    path("cart/lines/", views.CartLinesView.as_view()),
    path("orders/", views.OrderCreateView.as_view()),
    path("orders/mine/", views.MyOrdersView.as_view()),
    path("orders/<uuid:pk>/pay/", views.OrderPayView.as_view()),
    path("orders/<uuid:pk>/return/", views.OrderReturnView.as_view()),
]
