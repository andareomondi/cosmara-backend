from django.urls import path

from apps.payments import views

urlpatterns = [path("paystack/", views.PaystackWebhookView.as_view())]
