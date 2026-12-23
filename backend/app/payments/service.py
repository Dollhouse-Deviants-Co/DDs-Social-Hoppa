"""Payment service layer — the only code that touches payment tables.

Feature code elsewhere in the app calls has_entitlement() and nothing
else: it never imports a provider, never reads a Subscription row's
provider fields, and never learns what anything costs.
"""
from datetime import datetime

from flask import current_app

from ..extensions import db
from ..models import (
    Entitlement,
    PaymentCustomer,
    PaymentWebhookEvent,
    Subscription,
)
from .base import PaymentError
from .fake import FakeProvider
from .stripe_provider import StripeProvider

# Provider subscription statuses that hold an entitlement.
GRANTING_STATUSES = {"active", "trialing"}

# Event types that revoke the entitlement they carry.
_REVOKING_TYPES = {"subscription.cancelled"}


def get_provider(name=None):
    """Build the configured provider (PAYMENT_PROVIDER, default 'fake'
    for dev/tests). Providers are cheap value objects; routes build one
    per request so config changes never need a restart of shared state —
    except FakeProvider subscription state, which tests reach through
    app.extensions['fake_payment_provider'] when they need it."""
    name = (name or current_app.config.get("PAYMENT_PROVIDER", "fake")).lower()
    if name == "fake":
        fake = current_app.extensions.get("fake_payment_provider")
        if fake is None:
            fake = FakeProvider(
                webhook_secret=current_app.config.get(
                    "FAKE_PAYMENT_WEBHOOK_SECRET", "fake-webhook-secret"
                )
            )
            current_app.extensions["fake_payment_provider"] = fake
        return fake
    if name == "stripe":
        return StripeProvider(
            secret_key=current_app.config.get("STRIPE_SECRET_KEY"),
            webhook_secret=current_app.config.get("STRIPE_WEBHOOK_SECRET"),
        )
    raise PaymentError(f"Unknown payment provider: {name}")


# ---------------------------------------------------------------------------
# Entitlements — the app's side of the wall
# ---------------------------------------------------------------------------

def has_entitlement(user_id, feature_key):
    """True iff the user currently holds `feature_key`. This is THE check
    feature code uses; pricing and providers stay behind it."""
    if user_id is None:
        return False
    row = Entitlement.query.filter_by(
        user_id=user_id, feature_key=feature_key
    ).first()
    return bool(row and row.granted)


def set_entitlement(user_id, feature_key, granted, source):
    row = Entitlement.query.filter_by(
        user_id=user_id, feature_key=feature_key
    ).first()
    if row is None:
        row = Entitlement(user_id=user_id, feature_key=feature_key)
        db.session.add(row)
    row.granted = granted
    row.source = source
    return row


def get_or_create_customer(user, provider):
    """Return the user's PaymentCustomer row for `provider`, creating the
    provider-side customer mapping via a checkout-shaped call is NOT done
    here — the mapping is created at checkout time (see routes). This
    helper only reads."""
    return PaymentCustomer.query.filter_by(
        user_id=user.id, provider=provider.name
    ).first()


def store_customer_mapping(user, provider_name, provider_customer_id):
    row = PaymentCustomer.query.filter_by(
        user_id=user.id, provider=provider_name
    ).first()
    if row is None:
        row = PaymentCustomer(
            user_id=user.id,
            provider=provider_name,
            provider_customer_id=provider_customer_id,
        )
        db.session.add(row)
    else:
        row.provider_customer_id = provider_customer_id
    return row


# ---------------------------------------------------------------------------
# Webhook processing — idempotent by the PaymentWebhookEvent ledger
# ---------------------------------------------------------------------------

def _parse_dt(raw):
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None


def process_webhook_event(provider, payload: bytes, signature: str):
    """Verify + apply one webhook delivery.

    Returns ("processed" | "duplicate", event). Raises
    WebhookSignatureError before touching the database on a bad
    signature, and PaymentError for malformed events. Replays are safe:
    the ledger row makes a second delivery a no-op.
    """
    event = provider.verify_webhook_signature(payload=payload, signature=signature)
    if not event.get("id") or not event.get("type"):
        raise PaymentError("Webhook event is missing id or type.")

    already = PaymentWebhookEvent.query.filter_by(
        provider=provider.name, provider_event_id=event["id"]
    ).first()
    if already is not None:
        return "duplicate", event

    db.session.add(
        PaymentWebhookEvent(
            provider=provider.name,
            provider_event_id=event["id"],
            event_type=event["type"],
        )
    )

    customer = None
    if event.get("provider_customer_id"):
        customer = PaymentCustomer.query.filter_by(
            provider=provider.name,
            provider_customer_id=event["provider_customer_id"],
        ).first()

    if customer is not None:
        user_id = customer.user_id
        source = f"{provider.name}_webhook"

        if event.get("provider_subscription_id"):
            sub = Subscription.query.filter_by(
                provider_subscription_id=event["provider_subscription_id"]
            ).first()
            if sub is None:
                sub = Subscription(
                    user_id=user_id,
                    provider=provider.name,
                    provider_subscription_id=event["provider_subscription_id"],
                )
                db.session.add(sub)
            if event.get("status"):
                sub.status = event["status"]
            sub.current_period_end = _parse_dt(event.get("current_period_end"))
            sub.cancel_at_period_end = bool(event.get("cancel_at_period_end"))

        feature_key = event.get("feature_key")
        if feature_key:
            if event["type"] in _REVOKING_TYPES:
                set_entitlement(user_id, feature_key, False, source)
            elif event.get("status") is not None:
                set_entitlement(
                    user_id, feature_key,
                    event["status"] in GRANTING_STATUSES, source,
                )
            elif event["type"] == "checkout.completed":
                # Checkout completed with no explicit status: the purchase
                # happened; subscription status events will refine it.
                set_entitlement(user_id, feature_key, True, source)

    db.session.commit()
    return "processed", event
