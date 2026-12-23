"""Payment routes (Batch 1.75).

  POST /payments/checkout            (auth) start provider-hosted checkout
  GET  /payments/subscription        (auth) my subscription mirror + status
  POST /payments/cancel              (auth) cancel at period end
  POST /payments/webhook/<provider>  (signature-verified, no session)

Checkout is provider-hosted: this API returns a URL and the user's
browser deals with the provider directly. No card data ever reaches
these routes — there is nothing in any request body here that could
carry it, by design.
"""
from flask import Blueprint, jsonify, request

from ..auth import current_user
from ..extensions import db
from ..models import Subscription
from .base import PaymentError, ProviderNotConfigured, WebhookSignatureError
from .service import (
    get_provider,
    process_webhook_event,
    store_customer_mapping,
)

payments_bp = Blueprint("payments", __name__, url_prefix="/payments")


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


@payments_bp.route("/checkout", methods=["POST"])
def checkout():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    feature_key = data.get("feature_key")
    if not feature_key:
        return jsonify({"error": "feature_key is required."}), 400
    provider = get_provider()
    try:
        session = provider.create_checkout_session(
            user=user,
            feature_key=feature_key,
            success_url=data.get("success_url", "/billing/success"),
            cancel_url=data.get("cancel_url", "/billing/cancelled"),
        )
    except ProviderNotConfigured as exc:
        return jsonify({"error": str(exc)}), 503
    except PaymentError as exc:
        return jsonify({"error": str(exc)}), 502
    store_customer_mapping(user, provider.name, session["provider_customer_id"])
    db.session.commit()
    return jsonify({
        "checkout_url": session["url"],
        "session_id": session["id"],
        "provider": provider.name,
    })


@payments_bp.route("/subscription", methods=["GET"])
def my_subscription():
    user, err = _require_user()
    if err:
        return err
    sub = (
        Subscription.query.filter_by(user_id=user.id)
        .order_by(Subscription.updated_at.desc())
        .first()
    )
    if sub is None:
        return jsonify({"subscription": None})
    return jsonify({
        "subscription": {
            "provider": sub.provider,
            "status": sub.status,
            "current_period_end": sub.current_period_end.isoformat()
            if sub.current_period_end else None,
            "cancel_at_period_end": sub.cancel_at_period_end,
        }
    })


@payments_bp.route("/cancel", methods=["POST"])
def cancel():
    user, err = _require_user()
    if err:
        return err
    sub = (
        Subscription.query.filter_by(user_id=user.id)
        .order_by(Subscription.updated_at.desc())
        .first()
    )
    if sub is None:
        return jsonify({"error": "No subscription to cancel."}), 404
    provider = get_provider(sub.provider)
    try:
        result = provider.cancel_subscription(
            provider_subscription_id=sub.provider_subscription_id,
            at_period_end=True,
        )
    except ProviderNotConfigured as exc:
        return jsonify({"error": str(exc)}), 503
    except PaymentError as exc:
        return jsonify({"error": str(exc)}), 502
    sub.status = result.get("status", sub.status)
    sub.cancel_at_period_end = bool(result.get("cancel_at_period_end", True))
    db.session.commit()
    return jsonify({"ok": True, "status": sub.status,
                    "cancel_at_period_end": sub.cancel_at_period_end})


@payments_bp.route("/webhook/<provider_name>", methods=["POST"])
def webhook(provider_name):
    try:
        provider = get_provider(provider_name)
    except PaymentError:
        return jsonify({"error": "Unknown payment provider."}), 404
    payload = request.get_data(cache=True) or b""
    signature = (
        request.headers.get("Stripe-Signature")
        or request.headers.get("X-Webhook-Signature")
        or ""
    )
    try:
        outcome, _event = process_webhook_event(provider, payload, signature)
    except WebhookSignatureError:
        return jsonify({"error": "Signature verification failed."}), 400
    except ProviderNotConfigured as exc:
        return jsonify({"error": str(exc)}), 503
    except PaymentError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"ok": True, "outcome": outcome})
