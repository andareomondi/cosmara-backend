from django.urls import path

from apps.shop import views

urlpatterns = [
    path("products/", views.StaffProductListCreateView.as_view()),
    path("products/<uuid:pk>/", views.StaffProductDetailView.as_view()),
    path("settings/", views.StaffSettingsView.as_view()),
    path("orders/", views.StaffOrderListView.as_view()),
    path("orders/<uuid:pk>/step/", views.StaffOrderStepView.as_view()),
    path("orders/<uuid:pk>/return/", views.StaffOrderReturnView.as_view()),
]
