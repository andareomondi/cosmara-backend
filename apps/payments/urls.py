from django.urls import path

from apps.payments import views

urlpatterns = [
    path("mpesa/", views.MpesaCallbackView.as_view()),
    path("paystack/", views.PaystackWebhookView.as_view()),
]
