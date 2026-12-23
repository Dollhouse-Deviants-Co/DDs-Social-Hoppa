"""Payment provider interface (Batch 1.75 base layer).

Every payment provider — Stripe today, anything else later — implements
this one contract. The rest of the app (routes, webhook processing,
entitlements) talks ONLY to this interface, never to a provider SDK.

Design rules:
- Checkout is provider-hosted. This API returns a provider checkout URL;
  card data goes from the user's browser straight to the provider and
  never touches our servers or database.
- Webhooks are the source of truth for subscription state. A provider
  must verify webhook signatures itself (verify_webhook_signature) and
  return a NORMALIZED event dict:

      {
        "id": "<provider event id>",
        "type": "checkout.completed" | "subscription.activated"
                | "subscription.updated" | "subscription.cancelled",
        "provider_customer_id": str,
        "provider_subscription_id": str | None,
        "status": str | None,                # provider subscription status
        "current_period_end": str | None,    # ISO-8601
        "cancel_at_period_end": bool,
        "feature_key": str | None,           # entitlement this event moves
      }

  Pricing and tiers are deliberately absent: which feature a purchase
  grants arrives with the event, so pricing can change without code.
"""
from abc import ABC, abstractmethod


class PaymentError(RuntimeError):
    """A provider operation failed in a way the user can be told about."""


class ProviderNotConfigured(PaymentError):
    """The provider is selected but its credentials are not set."""


class WebhookSignatureError(PaymentError):
    """A webhook payload failed signature verification. Never process it."""


class PaymentProvider(ABC):
    #: Short provider name, stored on payment rows ("stripe", "fake").
    name = "base"

    @abstractmethod
    def create_checkout_session(self, *, user, feature_key, success_url, cancel_url):
        """Create a provider-hosted checkout session for `user`.

        Returns {"id": session_id, "url": hosted_url,
                 "provider_customer_id": str}. Implementations must get or
        create the provider customer for the user and persist the mapping
        via the returned provider_customer_id (the service layer stores it).
        """

    @abstractmethod
    def get_subscription_status(self, *, provider_subscription_id):
        """Return {"status": str, "current_period_end": iso|None,
        "cancel_at_period_end": bool} for a provider subscription."""

    @abstractmethod
    def cancel_subscription(self, *, provider_subscription_id, at_period_end=True):
        """Cancel (or schedule cancellation of) a subscription.
        Returns the same shape as get_subscription_status."""

    @abstractmethod
    def verify_webhook_signature(self, *, payload: bytes, signature: str):
        """Verify a raw webhook payload and return the NORMALIZED event
        dict described in this module's docstring.

        Raises WebhookSignatureError on any verification failure — callers
        must treat that as 'do not process, respond 400'."""
