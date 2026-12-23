"""Payments base layer (Batch 1.75).

Provider-abstracted by design: feature code checks entitlements through
app.payments.service.has_entitlement and never talks to a provider.
Card data never touches this codebase — checkout is provider-hosted and
the schema stores only provider ids, statuses, and entitlement flags.
"""
from .base import (
    PaymentError,
    PaymentProvider,
    ProviderNotConfigured,
    WebhookSignatureError,
)
from .service import get_provider, has_entitlement

__all__ = [
    "PaymentError",
    "PaymentProvider",
    "ProviderNotConfigured",
    "WebhookSignatureError",
    "get_provider",
    "has_entitlement",
]
