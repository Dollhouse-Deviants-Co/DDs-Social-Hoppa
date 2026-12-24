"""Connections + unified inbox API (Batch 3 — Aggregator core).

Endpoints (all authenticated):
  GET    /connections                      surfaces, capabilities,
                                           configuration, my status
  GET    /connections/<platform>/connect   start OAuth (redirect) —
                                           503 honest "not configured
                                           yet" when env credentials
                                           are absent; never faked
  GET    /connections/<platform>/callback  OAuth return (delegates to
                                           the platform module)
  DELETE /connections/<platform>           disconnect: local tokens
                                           revoked (rows deleted)
  POST   /connections/<platform>/sync      pull own posts / mentions /
                                           replies; record signals
  GET    /inbox                            merged, time-ordered stream
                                           across connected platforms

The X flow itself lives in platforms/twitter.py (the migrated PKCE
pattern); this module frames it as one surface among many — the
architecture carries 20+ surfaces, rollout order is sequencing only.
"""
from flask import Blueprint, current_app, jsonify, redirect, request

from .auth import current_user
from .extensions import db
from .models import InboxItem, PlatformCapability, SocialAccount
from .platforms import providers as providers_mod
from .sync_engine import sync_account

connections_bp = Blueprint("connections", __name__)

CAPABILITY_FIELDS = (
    "can_read_own_content", "can_read_replies", "can_read_mentions",
    "can_read_insights", "can_read_trends", "can_post", "can_schedule",
    "grants_home_feed",
)


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


def _capabilities_json(row):
    if row is None:
        return None
    return {field: bool(getattr(row, field)) for field in CAPABILITY_FIELDS}


def _account_json(account):
    if account is None:
        return None
    return {
        "platform_user_id": account.platform_user_id,
        "status": account.status,
        "scopes": account.scopes,
        "connected_at": account.created_at.isoformat() if account.created_at else None,
    }


def _surface_json(user, surface):
    platform = surface["platform"]
    capability = PlatformCapability.query.filter_by(platform=platform).first()
    account = (SocialAccount.query
               .filter_by(user_id=user.id, platform=platform, status="connected")
               .order_by(SocialAccount.id.asc()).first())
    has_provider = platform in providers_mod.PROVIDERS and (
        platform != "fake" or providers_mod.fake_enabled(current_app.config))
    configured = providers_mod.platform_configured(platform) and has_provider
    return {
        "platform": platform,
        "label": surface["label"],
        "capabilities": _capabilities_json(capability),
        "capability_notes": capability.notes if capability else None,
        "configured": configured,
        "connectable": has_provider,
        "account": _account_json(account),
    }


@connections_bp.route("/connections", methods=["GET"])
def list_connections():
    user, err = _require_user()
    if err:
        return err
    surfaces = [_surface_json(user, s) for s in providers_mod.SURFACES]
    if providers_mod.fake_enabled(current_app.config):
        surfaces.append(_surface_json(user, {
            "platform": "fake", "label": "Demo connection (test data)",
        }))
    return jsonify({"connections": surfaces})


@connections_bp.route("/connections/<platform>/connect", methods=["GET"])
def connect(platform):
    user, err = _require_user()
    if err:
        return err
    if platform == "fake":
        if not providers_mod.fake_enabled(current_app.config):
            return jsonify({
                "error": "The demo connection is only available in test "
                         "and development builds."
            }), 503
        account = SocialAccount.query.filter_by(
            user_id=user.id, platform="fake",
            platform_user_id="fake-me").first()
        if account is None:
            account = SocialAccount(
                user_id=user.id, platform="fake", platform_user_id="fake-me")
            db.session.add(account)
        # Fixture tokens — encrypted at rest like any other token,
        # and never usable against a real service.
        account.access_token = "fake-access-token"
        account.refresh_token = "fake-refresh-token"
        account.scopes = "demo"
        account.status = "connected"
        db.session.commit()
        return jsonify({
            "connected": True, "platform": "fake", "demo": True,
            "note": "Demo connection — everything it syncs is labelled "
                    "demo data, never your real posts.",
        })
    if platform not in providers_mod.PROVIDERS:
        return jsonify({
            "error": f"{platform} cannot be connected yet — its connector "
                     "has not landed. Nothing was connected."
        }), 503
    if not providers_mod.platform_configured(platform):
        return jsonify({
            "error": f"{platform} is not configured yet — the app "
                     "credentials for it have not been added. Nothing "
                     "was connected."
        }), 503
    if platform == "twitter":
        # The PKCE flow lives in the platform module (Batch 0 pattern).
        return redirect("/auth/twitter/login")
    return jsonify({"error": f"No connect flow for {platform} yet."}), 503


@connections_bp.route("/connections/<platform>/callback", methods=["GET"])
def callback(platform):
    user, err = _require_user()
    if err:
        return err
    if platform == "twitter":
        target = "/auth/twitter/callback"
        if request.query_string:
            target += "?" + request.query_string.decode("utf-8", "replace")
        return redirect(target)
    return jsonify({"error": f"No callback flow for {platform}."}), 404


@connections_bp.route("/connections/<platform>", methods=["DELETE"])
def disconnect(platform):
    user, err = _require_user()
    if err:
        return err
    rows = SocialAccount.query.filter_by(user_id=user.id, platform=platform).all()
    if not rows:
        return jsonify({"error": "That platform is not connected."}), 404
    for row in rows:
        db.session.delete(row)  # local tokens revoked with the row
    db.session.commit()
    return jsonify({"ok": True, "platform": platform, "disconnected": len(rows)})


@connections_bp.route("/connections/<platform>/sync", methods=["POST"])
def sync(platform):
    user, err = _require_user()
    if err:
        return err
    account = (SocialAccount.query
               .filter_by(user_id=user.id, platform=platform, status="connected")
               .order_by(SocialAccount.id.asc()).first())
    if account is None:
        return jsonify({"error": "Connect that platform first."}), 409
    provider = providers_mod.get_provider(platform, current_app.config)
    if provider is None:
        return jsonify({
            "error": f"No sync provider for {platform} yet."
        }), 503
    try:
        counts = sync_account(user, account, provider)
    except Exception as exc:  # provider/network failure — say so plainly
        db.session.rollback()
        return jsonify({
            "error": f"Sync failed for {platform}: {exc.__class__.__name__}. "
                     "Nothing was half-saved; try again."
        }), 502
    return jsonify({"ok": True, "platform": platform, "synced": counts})


def _inbox_json(row):
    return {
        "id": row.id,
        "platform": row.platform,
        "platform_item_id": row.platform_item_id,
        "kind": row.kind,
        "author_handle": row.author_handle,
        "author_display_name": row.author_display_name,
        "body": row.body,
        "in_reply_to_id": row.in_reply_to_id,
        "topics": row.topics or [],
        "engagement": row.engagement or {},
        "demo": bool(row.demo),
        "occurred_at": row.occurred_at.isoformat() if row.occurred_at else None,
    }


@connections_bp.route("/inbox", methods=["GET"])
def inbox():
    user, err = _require_user()
    if err:
        return err
    query = InboxItem.query.filter_by(user_id=user.id)
    platform = request.args.get("platform")
    if platform:
        query = query.filter(InboxItem.platform == platform)
    kind = request.args.get("kind")
    if kind:
        kinds = [k.strip() for k in kind.split(",") if k.strip()]
        query = query.filter(InboxItem.kind.in_(kinds))
    rows = (query.order_by(InboxItem.occurred_at.desc(), InboxItem.id.desc())
            .limit(200).all())
    connected = (SocialAccount.query
                 .filter_by(user_id=user.id, status="connected").count())
    return jsonify({
        "items": [_inbox_json(r) for r in rows],
        "connected_platforms": connected,
        "empty_copy": (
            "Nothing here yet — connect an account and sync, and your "
            "posts, mentions, and replies gather here."
            if not rows else None),
    })
