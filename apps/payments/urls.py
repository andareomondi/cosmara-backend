from django.urls import path

from apps.payments import views

urlpatterns = [
    path("<str:kind>/<uuid:record_id>/status/", views.PaymentStatusView.as_view()),
    path("<str:kind>/<uuid:record_id>/resend/", views.PaymentResendView.as_view()),
    path("paystack/callback/", views.PaystackCallbackView.as_view()),
]
