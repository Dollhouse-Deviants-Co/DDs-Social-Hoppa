"""Accessibility settings API (Batch 1.75) — the Sensory Suite as data.

  GET /accessibility/settings   (auth) my settings (SOP defaults if unset)
  PUT /accessibility/settings   (auth) partial update, validated

Defaults follow AGENTS.md SOPs: tooltips ON at ~500ms, large scrollbars
ON at 50px, palette "standard". Settings persist per user — including
teen-tier users, whose accessibility needs are not lesser.

The frontend mirrors these keys 1:1 (frontend/src/settings/), and the
palette KEYS here are the palette file names there: standard + the 7
typed colorblind palettes from the Accessibility Suite SOP.
"""
from flask import Blueprint, jsonify, request

from .auth import current_user
from .extensions import db
from .models import AccessibilitySettings

accessibility_bp = Blueprint("accessibility", __name__, url_prefix="/accessibility")

PALETTES = [
    "standard",
    "deuteranomaly",
    "protanomaly",
    "deuteranopia",
    "protanopia",
    "tritanomaly",
    "tritanopia",
    "achromatopsia",
]

# SOP defaults — the single source both the API and the frontend seed from.
DEFAULTS = {
    "palette": "standard",
    "tooltips_enabled": True,
    "tooltip_delay_ms": 500,
    "scrollbar_enabled": True,
    "scrollbar_width": 50,
    "safe_motion": False,
    "text_scale": 1.0,
    "high_contrast": False,
}

# Inclusive validation ranges. Scrollbar width range is the SOP's
# ~24–64px; tooltip delay and text scale get sane, generous bounds.
_RANGES = {
    "tooltip_delay_ms": (0, 3000),
    "scrollbar_width": (24, 64),
    "text_scale": (0.75, 2.0),
}
_BOOL_KEYS = {"tooltips_enabled", "scrollbar_enabled", "safe_motion", "high_contrast"}


def serialize(row):
    if row is None:
        return dict(DEFAULTS)
    return {
        "palette": row.palette,
        "tooltips_enabled": row.tooltips_enabled,
        "tooltip_delay_ms": row.tooltip_delay_ms,
        "scrollbar_enabled": row.scrollbar_enabled,
        "scrollbar_width": row.scrollbar_width,
        "safe_motion": row.safe_motion,
        "text_scale": row.text_scale,
        "high_contrast": row.high_contrast,
    }


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


def _get_or_create(user):
    row = AccessibilitySettings.query.filter_by(user_id=user.id).first()
    if row is None:
        row = AccessibilitySettings(user_id=user.id, **DEFAULTS)
        db.session.add(row)
        db.session.commit()
    return row


@accessibility_bp.route("/settings", methods=["GET"])
def get_settings():
    user, err = _require_user()
    if err:
        return err
    row = AccessibilitySettings.query.filter_by(user_id=user.id).first()
    return jsonify({"settings": serialize(row), "palettes": PALETTES})


@accessibility_bp.route("/settings", methods=["PUT"])
def put_settings():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    unknown = set(data) - set(DEFAULTS)
    if unknown:
        return jsonify({"error": f"Unknown settings: {', '.join(sorted(unknown))}"}), 400

    if "palette" in data and data["palette"] not in PALETTES:
        return jsonify({
            "error": "palette must be one of: " + ", ".join(PALETTES)
        }), 400

    for key in _BOOL_KEYS & set(data):
        if not isinstance(data[key], bool):
            return jsonify({"error": f"{key} must be true or false."}), 400

    for key, (lo, hi) in _RANGES.items():
        if key in data:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return jsonify({"error": f"{key} must be a number."}), 400
            if not lo <= value <= hi:
                return jsonify({"error": f"{key} must be between {lo} and {hi}."}), 400

    row = _get_or_create(user)
    for key, value in data.items():
        setattr(row, key, value)
    db.session.commit()
    return jsonify({"settings": serialize(row), "palettes": PALETTES})
