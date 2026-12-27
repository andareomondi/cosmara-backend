"""Paystack client. The only place that talks to Paystack over the network."""

import hashlib
import hmac

import requests
from django.conf import settings

BASE = "https://api.paystack.co"


class ProviderError(Exception):
    pass


def _headers():
    return {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}", "Content-Type": "application/json"}


def initialize(email, amount_kes, reference, callback_url, metadata):
    """Create a checkout. Amount is sent in pesewas (KES x 100). Returns (authorization_url, access_code)."""
    body = {
        "email": email,
        "amount": int(amount_kes) * 100,
        "currency": "KES",
        "reference": reference,
        "callback_url": callback_url,
        "channels": ["card", "bank", "ussd", "qr", "mobile_money", "bank_transfer"],
        "metadata": metadata,
    }
    try:
        response = requests.post(f"{BASE}/transaction/initialize", json=body, headers=_headers(), timeout=20)
    except requests.RequestException as exc:
        raise ProviderError("Could not reach the payment provider.") from exc
    data = response.json() if response.content else {}
    if response.status_code != 200 or not data.get("status"):
        raise ProviderError(data.get("message") or "Could not start the payment.")
    return data["data"]["authorization_url"], data["data"]["access_code"]


def verify(reference):
    """Ask Paystack for the verified status of a transaction."""
    try:
        response = requests.get(f"{BASE}/transaction/verify/{reference}", headers=_headers(), timeout=20)
    except requests.RequestException as exc:
        raise ProviderError("Could not reach the payment provider.") from exc
    data = response.json() if response.content else {}
    if response.status_code != 200 or not data.get("status"):
        raise ProviderError(data.get("message") or "Could not verify the payment.")
    return data["data"]


def signature_valid(raw_body: bytes, signature: str) -> bool:
    if not signature:
        return False
    digest = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(digest, signature)
