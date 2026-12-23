"""User authentication: register / login / logout / me.

Batch 0 fixes from the Social-Hoppa-2 audit:
- Passwords are hashed with Werkzeug (the old models had a password_hash
  field but no hashing or auth routes anywhere).
- There is NO demo/dummy user fallback anywhere in this codebase.
- Registration enforces the 16+ age gate and stamps the 16–17 teen tier.
"""
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .age_gate import age_tier
from .extensions import db
from .models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _parse_dob(raw):
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    dob = _parse_dob(data.get("date_of_birth"))

    if not email or "@" not in email:
        return jsonify({"error": "A valid email is required."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400
    if dob is None:
        return jsonify({"error": "date_of_birth (YYYY-MM-DD) is required."}), 400

    tier = age_tier(dob)
    if tier == "under":
        # 16+ floor — no account is created.
        return jsonify({"error": "You must be at least 16 to use DD's - Social Hoppa'."}), 403

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with that email already exists."}), 409

    now = datetime.now(timezone.utc)
    user = User(
        email=email,
        password_hash=generate_password_hash(password),
        display_name=data.get("display_name"),
        date_of_birth=dob,
        teen_tier=(tier == "teen"),
        locale=data.get("locale", "en"),
        terms_accepted_at=now if data.get("terms_accepted") else None,
        data_processing_consented_at=now if data.get("terms_accepted") else None,
    )
    db.session.add(user)
    db.session.commit()

    session["user_id"] = user.id
    return jsonify({"id": user.id, "email": user.email, "teen_tier": user.teen_tier}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_id"] = user.id
    return jsonify({"id": user.id, "email": user.email, "teen_tier": user.teen_tier})


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})


@auth_bp.route("/me", methods=["GET"])
def me():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in."}), 401
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "Not logged in."}), 401
    return jsonify({
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "teen_tier": user.teen_tier,
        "locale": user.locale,
    })


def current_user():
    """Return the logged-in User or None. No fallback user exists, by design."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)
