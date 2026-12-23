"""Batch 1.75 — payments foundation tests.

Everything runs against the FAKE provider: no network, no real Stripe,
no real keys. Covered: provider contract via checkout, the webhook
pipeline (signed → granted, bad signature → 400, replay → no
double-grant, cancellation → revoked), the entitlement helper, and the
schema guard proving no card-shaped column exists anywhere.
"""
import re

import pytest

from app.extensions import db
from app.models import Entitlement, Subscription
from app.payments import has_entitlement
from app.payments.service import get_provider

FEATURE = "hoppa_plus"


def _register(client, adult_dob, email="buyer@example.com"):
    resp = client.post("/auth/register", json={
        "email": email,
        "password": "correct horse battery",
        "date_of_birth": adult_dob,
        "terms_accepted": True,
    })
    assert resp.status_code == 201
    return resp.get_json()["id"]


def _signed_event(client, app, event):
    provider = get_provider("fake")
    payload = provider.build_event_payload(event)
    return payload, provider.sign(payload)


def _checkout_event(user_customer_id, sub_id="sub_fake_0001", event_id="evt_1"):
    return {
        "id": event_id,
        "type": "subscription.activated",
        "data": {
            "provider_customer_id": user_customer_id,
            "provider_subscription_id": sub_id,
            "status": "active",
            "current_period_end": "2027-01-23T00:00:00+00:00",
            "feature_key": FEATURE,
        },
    }


def test_checkout_creates_customer_mapping_and_returns_hosted_url(client, app, adult_dob):
    _register(client, adult_dob)
    resp = client.post("/payments/checkout", json={"feature_key": FEATURE})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["provider"] == "fake"
    assert body["checkout_url"].startswith("https://payments.fake/checkout/")
    with app.app_context():
        from app.models import PaymentCustomer
        rows = PaymentCustomer.query.all()
        assert len(rows) == 1
        assert rows[0].provider_customer_id.startswith("cus_fake_")


def test_checkout_requires_login_and_feature_key(client, adult_dob):
    assert client.post("/payments/checkout", json={"feature_key": FEATURE}).status_code == 401
    _register(client, adult_dob)
    assert client.post("/payments/checkout", json={}).status_code == 400


def test_signed_webhook_grants_entitlement_and_mirrors_subscription(client, app, adult_dob):
    user_id = _register(client, adult_dob)
    client.post("/payments/checkout", json={"feature_key": FEATURE})
    with app.app_context():
        provider = get_provider("fake")
        customer_id = f"cus_fake_{user_id:04d}"
        payload, sig = _signed_event(client, app, _checkout_event(customer_id))
    resp = client.post(
        "/payments/webhook/fake", data=payload,
        headers={"X-Webhook-Signature": sig, "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["outcome"] == "processed"
    with app.app_context():
        assert has_entitlement(user_id, FEATURE) is True
        sub = Subscription.query.filter_by(user_id=user_id).one()
        assert sub.status == "active"
        assert sub.current_period_end is not None


def test_bad_signature_is_400_and_grants_nothing(client, app, adult_dob):
    user_id = _register(client, adult_dob)
    client.post("/payments/checkout", json={"feature_key": FEATURE})
    with app.app_context():
        payload, _sig = _signed_event(
            client, app, _checkout_event(f"cus_fake_{user_id:04d}")
        )
    resp = client.post(
        "/payments/webhook/fake", data=payload,
        headers={"X-Webhook-Signature": "deadbeef", "Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    with app.app_context():
        assert has_entitlement(user_id, FEATURE) is False
        assert Subscription.query.count() == 0


def test_replayed_event_does_not_double_grant(client, app, adult_dob):
    user_id = _register(client, adult_dob)
    client.post("/payments/checkout", json={"feature_key": FEATURE})
    with app.app_context():
        payload, sig = _signed_event(
            client, app, _checkout_event(f"cus_fake_{user_id:04d}")
        )
    headers = {"X-Webhook-Signature": sig, "Content-Type": "application/json"}
    assert client.post("/payments/webhook/fake", data=payload, headers=headers).status_code == 200
    second = client.post("/payments/webhook/fake", data=payload, headers=headers)
    assert second.status_code == 200
    assert second.get_json()["outcome"] == "duplicate"
    with app.app_context():
        assert Entitlement.query.filter_by(user_id=user_id, feature_key=FEATURE).count() == 1
        assert has_entitlement(user_id, FEATURE) is True
        from app.models import PaymentWebhookEvent
        assert PaymentWebhookEvent.query.count() == 1


def test_cancellation_event_revokes_entitlement(client, app, adult_dob):
    user_id = _register(client, adult_dob)
    client.post("/payments/checkout", json={"feature_key": FEATURE})
    customer_id = f"cus_fake_{user_id:04d}"
    with app.app_context():
        payload, sig = _signed_event(client, app, _checkout_event(customer_id))
    headers = {"X-Webhook-Signature": sig, "Content-Type": "application/json"}
    client.post("/payments/webhook/fake", data=payload, headers=headers)
    with app.app_context():
        assert has_entitlement(user_id, FEATURE) is True
        cancel_event = {
            "id": "evt_2",
            "type": "subscription.cancelled",
            "data": {
                "provider_customer_id": customer_id,
                "provider_subscription_id": "sub_fake_0001",
                "status": "canceled",
                "feature_key": FEATURE,
            },
        }
        payload, sig = _signed_event(client, app, cancel_event)
    headers = {"X-Webhook-Signature": sig, "Content-Type": "application/json"}
    resp = client.post("/payments/webhook/fake", data=payload, headers=headers)
    assert resp.status_code == 200
    with app.app_context():
        assert has_entitlement(user_id, FEATURE) is False


def test_stripe_provider_without_keys_refuses_cleanly(app):
    from app.payments.base import ProviderNotConfigured
    from app.payments.stripe_provider import StripeProvider

    provider = StripeProvider(secret_key=None, webhook_secret=None)
    with pytest.raises(ProviderNotConfigured):
        provider.get_subscription_status(provider_subscription_id="sub_x")
    with pytest.raises(ProviderNotConfigured):
        provider.verify_webhook_signature(payload=b"{}", signature="sig")


# ---------------------------------------------------------------------------
# Schema guard: no card-shaped data may EVER live in this schema.
# ---------------------------------------------------------------------------

_CARD_PATTERN = re.compile(
    r"(^|_)(card|pan|cvv|cvc|expiry|exp_month|exp_year|cardnumber)(_|$)"
)


def test_schema_has_no_card_shaped_columns(app):
    with app.app_context():
        offenders = []
        for table in db.metadata.tables.values():
            for column in table.columns:
                if _CARD_PATTERN.search(column.name.lower()):
                    offenders.append(f"{table.name}.{column.name}")
        assert offenders == [], f"Card-shaped columns found: {offenders}"
