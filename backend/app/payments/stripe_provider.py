"""Stripe provider — SCAFFOLD ONLY (Batch 1.75).

Real structure behind the provider interface, env-keyed, but Stripe
onboarding for this business is NOT submitted and nothing here goes live:
- No real keys exist anywhere in this repo; keys come from the
  environment (STRIPE_SECRET_KEY / STRIPE_WEBHOOK_SECRET).
- Without keys, every operation raises ProviderNotConfigured instead of
  reaching for the network.
- Tests never use this provider; they use FakeProvider.

When onboarding is completed later, the remaining work is: set the env
keys, create the product/price in Stripe, and pass its feature key at
checkout time. No schema or app-code changes are needed — that is the
point of the abstraction.
"""
from datetime import datetime, timezone

from .base import PaymentProvider, ProviderNotConfigured, WebhookSignatureError

# Stripe subscription statuses that mean "the user holds what they bought".
_ACTIVE_STATUSES = {"active", "trialing"}


def _iso(ts):
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


class StripeProvider(PaymentProvider):
    name = "stripe"

    def __init__(self, secret_key=None, webhook_secret=None):
        self.secret_key = secret_key
        self.webhook_secret = webhook_secret

    def _stripe(self):
        """Return the configured stripe module or raise — the single gate
        every live operation passes through."""
        if not self.secret_key:
            raise ProviderNotConfigured(
                "STRIPE_SECRET_KEY is not set. Stripe is scaffolded, not "
                "live: onboarding has not been submitted and no live "
                "charges are possible until keys are configured."
            )
        import stripe  # lazy: the package is only needed when Stripe is live

        stripe.api_key = self.secret_key
        return stripe

    def create_checkout_session(self, *, user, feature_key, success_url, cancel_url):
        stripe = self._stripe()
        # Customer first (provider-hosted checkout collects the card; we
        # only ever see Stripe's ids). The service layer persists the
        # customer mapping from the return value.
        customer = stripe.Customer.create(
            email=user.email,
            metadata={"hoppa_user_id": str(user.id)},
        )
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer=customer.id,
            success_url=success_url,
            cancel_url=cancel_url,
            # The feature this purchase grants rides in metadata so the
            # webhook can move the right entitlement without the app
            # hard-coding pricing or tiers.
            metadata={"feature_key": feature_key or "", "hoppa_user_id": str(user.id)},
            subscription_data={"metadata": {"feature_key": feature_key or ""}},
            line_items=[],  # price is chosen at onboarding time, never in code
        )
        return {
            "id": session.id,
            "url": session.url,
            "provider_customer_id": customer.id,
            "feature_key": feature_key,
        }

    def get_subscription_status(self, *, provider_subscription_id):
        stripe = self._stripe()
        sub = stripe.Subscription.retrieve(provider_subscription_id)
        return {
            "status": sub.status,
            "current_period_end": _iso(getattr(sub, "current_period_end", None)),
            "cancel_at_period_end": bool(getattr(sub, "cancel_at_period_end", False)),
        }

    def cancel_subscription(self, *, provider_subscription_id, at_period_end=True):
        stripe = self._stripe()
        if at_period_end:
            sub = stripe.Subscription.modify(
                provider_subscription_id, cancel_at_period_end=True
            )
        else:
            sub = stripe.Subscription.cancel(provider_subscription_id)
        return {
            "status": sub.status,
            "current_period_end": _iso(getattr(sub, "current_period_end", None)),
            "cancel_at_period_end": bool(getattr(sub, "cancel_at_period_end", False)),
        }

    def verify_webhook_signature(self, *, payload: bytes, signature: str):
        if not self.webhook_secret:
            raise ProviderNotConfigured(
                "STRIPE_WEBHOOK_SECRET is not set; Stripe webhooks cannot "
                "be verified, so none will be processed."
            )
        import stripe

        try:
            event = stripe.Webhook.construct_event(
                payload, signature, self.webhook_secret
            )
        except Exception as exc:  # stripe raises ValueError / SignatureVerificationError
            raise WebhookSignatureError(f"Stripe signature check failed: {exc}") from exc

        obj = (event.get("data") or {}).get("object") or {}
        metadata = obj.get("metadata") or {}
        event_type = {
            "checkout.session.completed": "checkout.completed",
            "customer.subscription.created": "subscription.activated",
            "customer.subscription.updated": "subscription.updated",
            "customer.subscription.deleted": "subscription.cancelled",
        }.get(event.get("type"), event.get("type"))

        subscription_id = obj.get("subscription") or obj.get("id")
        if event_type.startswith("checkout"):
            subscription_id = obj.get("subscription")
        current_period_end = obj.get("current_period_end")
        return {
            "id": event.get("id"),
            "type": event_type,
            "provider_customer_id": obj.get("customer"),
            "provider_subscription_id": subscription_id,
            "status": obj.get("status"),
            "current_period_end": _iso(current_period_end)
            if isinstance(current_period_end, (int, float))
            else current_period_end,
            "cancel_at_period_end": bool(obj.get("cancel_at_period_end", False)),
            "feature_key": metadata.get("feature_key") or None,
        }

    @staticmethod
    def status_grants(status):
        return status in _ACTIVE_STATUSES
