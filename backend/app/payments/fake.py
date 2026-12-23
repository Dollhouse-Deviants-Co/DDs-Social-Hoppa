"""Fake payment provider — dev and tests only.

Implements the full provider contract with deterministic ids and
HMAC-SHA256 webhook signatures, so the webhook → subscription →
entitlement pipeline is testable end-to-end with no network and no real
payment credentials. It moves no money and must never be selected in
production (config refuses PAYMENT_PROVIDER=fake without an explicit
FAKE_PAYMENTS_OK acknowledgement outside tests).
"""
import hashlib
import hmac
import json

from .base import PaymentProvider, WebhookSignatureError


class FakeProvider(PaymentProvider):
    name = "fake"

    def __init__(self, webhook_secret="fake-webhook-secret"):
        self.webhook_secret = webhook_secret
        self._subscriptions = {}  # provider_subscription_id -> status dict
        self._counter = 0

    # -- signing helpers (tests use these to build signed payloads) ------

    def sign(self, payload: bytes) -> str:
        return hmac.new(
            self.webhook_secret.encode(), payload, hashlib.sha256
        ).hexdigest()

    def build_event_payload(self, event: dict) -> bytes:
        return json.dumps(event).encode()

    # -- provider contract ------------------------------------------------

    def _next_id(self, prefix):
        self._counter += 1
        return f"{prefix}_fake_{self._counter:04d}"

    def create_checkout_session(self, *, user, feature_key, success_url, cancel_url):
        customer_id = f"cus_fake_{user.id:04d}"
        session_id = self._next_id("cs")
        return {
            "id": session_id,
            "url": f"https://payments.fake/checkout/{session_id}",
            "provider_customer_id": customer_id,
            "feature_key": feature_key,
        }

    def get_subscription_status(self, *, provider_subscription_id):
        sub = self._subscriptions.get(provider_subscription_id)
        if sub is None:
            return {"status": "incomplete", "current_period_end": None,
                    "cancel_at_period_end": False}
        return dict(sub)

    def cancel_subscription(self, *, provider_subscription_id, at_period_end=True):
        sub = self._subscriptions.setdefault(
            provider_subscription_id,
            {"status": "active", "current_period_end": None,
             "cancel_at_period_end": False},
        )
        if at_period_end:
            sub["cancel_at_period_end"] = True
        else:
            sub["status"] = "canceled"
        return dict(sub)

    def verify_webhook_signature(self, *, payload: bytes, signature: str):
        expected = self.sign(payload)
        if not signature or not hmac.compare_digest(expected, signature):
            raise WebhookSignatureError("Fake provider signature mismatch.")
        try:
            raw = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise WebhookSignatureError("Fake provider payload is not JSON.") from exc
        data = raw.get("data") or {}
        return {
            "id": raw.get("id"),
            "type": raw.get("type"),
            "provider_customer_id": data.get("provider_customer_id"),
            "provider_subscription_id": data.get("provider_subscription_id"),
            "status": data.get("status"),
            "current_period_end": data.get("current_period_end"),
            "cancel_at_period_end": bool(data.get("cancel_at_period_end", False)),
            "feature_key": data.get("feature_key"),
        }

    # -- test/dev convenience ---------------------------------------------

    def register_subscription(self, provider_subscription_id, status_dict):
        """Seed a subscription status (the fake's 'provider-side' state)."""
        self._subscriptions[provider_subscription_id] = dict(status_dict)
