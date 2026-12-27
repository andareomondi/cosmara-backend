"""Clients for M-Pesa (Daraja STK push) and Paystack. Network code lives only here."""

import base64
import hashlib
import hmac
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.conf import settings


class ProviderError(Exception):
    pass


class MpesaClient:
    def __init__(self, cfg):
        self.cfg = cfg
        self.base = (
            "https://sandbox.safaricom.co.ke" if cfg["ENV"] != "production" else "https://api.safaricom.co.ke"
        )

    def _token(self):
        credentials = f"{self.cfg['CONSUMER_KEY']}:{self.cfg['CONSUMER_SECRET']}".encode()
        response = requests.get(
            f"{self.base}/oauth/v1/generate?grant_type=client_credentials",
            headers={"Authorization": "Basic " + base64.b64encode(credentials).decode()},
            timeout=15,
        )
        if response.status_code != 200:
            raise ProviderError("M-Pesa authentication failed.")
        return response.json()["access_token"]

    def stk_push(self, phone, amount, reference, description):
        """Ask the customer's phone to approve a payment. Returns the CheckoutRequestID."""
        timestamp = datetime.now(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(
            f"{self.cfg['SHORTCODE']}{self.cfg['PASSKEY']}{timestamp}".encode()
        ).decode()
        response = requests.post(
            f"{self.base}/mpesa/stkpush/v1/processrequest",
            headers={"Authorization": f"Bearer {self._token()}"},
            json={
                "BusinessShortCode": self.cfg["SHORTCODE"],
                "Password": password,
                "Timestamp": timestamp,
                "TransactionType": "CustomerPayBillOnline",
                "Amount": int(amount),
                "PartyA": phone,
                "PartyB": self.cfg["SHORTCODE"],
                "PhoneNumber": phone,
                "CallBackURL": self.cfg["CALLBACK_URL"],
                "AccountReference": reference[:12],
                "TransactionDesc": description[:13],
            },
            timeout=20,
        )
        body = response.json() if response.content else {}
        if response.status_code != 200 or str(body.get("ResponseCode")) != "0":
            raise ProviderError(body.get("errorMessage") or "M-Pesa could not start the payment.")
        return body["CheckoutRequestID"]


class PaystackClient:
    base = "https://api.paystack.co"

    def __init__(self, secret):
        self.secret = secret

    def initialize(self, email, amount_minor, reference, callback_url):
        response = requests.post(
            f"{self.base}/transaction/initialize",
            headers={"Authorization": f"Bearer {self.secret}"},
            json={"email": email, "amount": int(amount_minor), "reference": reference,
                  "currency": "KES", "callback_url": callback_url},
            timeout=20,
        )
        body = response.json() if response.content else {}
        if response.status_code != 200 or not body.get("status"):
            raise ProviderError(body.get("message") or "Paystack could not start the payment.")
        return body["data"]["authorization_url"]

    @staticmethod
    def signature_valid(raw_body, signature, secret):
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, signature or "")


def mpesa_client():
    return MpesaClient(settings.MPESA)


def paystack_client():
    return PaystackClient(settings.PAYSTACK_SECRET_KEY)
