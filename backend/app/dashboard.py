"""Dashboard API — Batch 2 (Jax v1 + dashboard shell data).

Endpoints (all authenticated, session auth from Batch 0):
  GET    /presets                    the preset gallery (PLAN.md §4)
  POST   /presets/<slug>/apply       start from a preset: writes a new
                                     persona version on the same rulers
  GET    /persona/presentation       my chosen Jax presentation
  PUT    /persona/presentation       set it (user-chosen ONLY — never
                                     inferred from scores, PLAN.md §4)
  GET    /persona/appearance         my Jax appearance + options
  PUT    /persona/appearance         set any of fur_base / fur_pattern /
                                     markings / eye_color /
                                     eye_color_left / eye_color_right /
                                     ears / mobility_aid /
                                     limb_difference / arm_position /
                                     vision_presentation / hearing_left /
                                     hearing_right /
                                     down_syndrome_features /
                                     dental / corrective_eyewear /
                                     prosthetic_arm_left /
                                     prosthetic_arm_right /
                                     prosthetic_leg_left /
                                     prosthetic_leg_right /
                                     amputation_arm_left /
                                     amputation_arm_right /
                                     amputation_leg_left /
                                     amputation_leg_right /
                                     communication_aid / assistance_dog /
                                     hemiparesis / arm_limp_left /
                                     arm_limp_right / facial_droop /
                                     extra_devices
                                     (user-chosen ONLY, grounded in real
                                     rabbit coats — app/appearance_data.py;
                                     eye_color sets both eyes, the side
                                     fields set one eye each; body &
                                     devices are first-class choices —
                                     the avatar represents the user)
  GET    /representation-requests    MY representation requests only,
                                     with their honest statuses
  POST   /representation-requests    ask for a device / representation
                                     that isn't listed yet (or report
                                     a bug) — stored, listed back,
                                     reviewable. No fake promises.
  GET    /interests                  my interest picks
  POST   /interests                  add a pick (topic | format | platform)
  DELETE /interests/<id>             remove one of my picks
  GET    /heat                       PLACEHOLDER heat lanes, fed by my
                                     interest picks only. No platform
                                     data, no invented posts — the
                                     response says so, in its copy.

Persona data stays structurally separate from account content: applying
a preset or setting a presentation never touches posts (models.py).
"""
from flask import Blueprint, jsonify, request

from .appearance_data import (
    ALL_APPEARANCE_FIELDS,
    APPEARANCE_FIELDS,
    BODY_FIELDS,
    BOOLEAN_FIELDS,
    EXTRA_DEVICES_FIELD,
    EYE_COLORS,
    EYE_SIDE_FIELDS,
    appearance_options,
    clean_extra_devices,
    is_valid,
    is_valid_eye,
)
from .auth import current_user
from .extensions import db
from .i18n import t
from .models import (
    DimensionScore,
    Interest,
    PersonaProfile,
    Preset,
    RepresentationRequest,
)
from .quiz.scoring import behavior_hints

dashboard_bp = Blueprint("dashboard", __name__)

# The identity list is Sonja's (Dec 23): a labeled selection, plus a
# self-describe free-text option. This is the user's identity choice
# ("I identify as") — distinct from, and never inferred from, scores.
PRESENTATIONS = (
    "male", "female", "trans-male", "trans-female", "non-binary",
    "gender-fluid", "agender", "ambiguous", "self-describe",
)
INTEREST_KINDS = ("topic", "format", "platform")

# Preset-applied scores are a chosen starting point, not a measurement.
# Stored confidence says exactly that: middling, honest, sharpened by
# the quiz whenever the user answers (PLAN.md §4, three doors, one Jax).
PRESET_CONFIDENCE = 0.5

# The stance a preset starts under — the default lens (PLAN.md §3.3).
DEFAULT_STANCE = "as_i_am"


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


def _preset_json(preset):
    return {
        "slug": preset.slug,
        "name": preset.name,
        "dimension_settings": preset.dimension_settings,
        "presentation": preset.presentation,
        "voice_pack": preset.voice_pack,
        "sample_lines": preset.sample_lines,
        "rules": preset.rules,
    }


@dashboard_bp.route("/presets", methods=["GET"])
def list_presets():
    user, err = _require_user()
    if err:
        return err
    presets = Preset.query.order_by(Preset.id.asc()).all()
    return jsonify({"presets": [_preset_json(p) for p in presets]})


@dashboard_bp.route("/presets/<slug>/apply", methods=["POST"])
def apply_preset(slug):
    user, err = _require_user()
    if err:
        return err
    preset = Preset.query.filter_by(slug=slug).first()
    if preset is None:
        return jsonify({"error": "That preset is not available."}), 404

    data = request.get_json(silent=True) or {}
    stance = data.get("stance") or DEFAULT_STANCE
    from .quiz.copy import STANCES
    if stance not in STANCES:
        return jsonify({"error": "A valid stance is required."}), 400

    last = (
        PersonaProfile.query.filter_by(user_id=user.id, stance=stance)
        .order_by(PersonaProfile.version.desc())
        .first()
    )
    version = (last.version + 1) if last else 1

    # The user's own presentation choice wins over the preset's default;
    # the preset only fills the gap when the user has not chosen yet.
    presentation = user.jax_presentation or preset.presentation.get("default")

    scores = {
        dim: {"score": value, "confidence": PRESET_CONFIDENCE, "answers": 0}
        for dim, value in preset.dimension_settings.items()
    }
    profile = PersonaProfile(
        user_id=user.id,
        stance=stance,
        version=version,
        is_active_presentation=True,
        archived=False,
        presentation=presentation,
        behavior_hints=behavior_hints(scores, preset.voice_pack.get("humor_style")),
    )
    db.session.add(profile)
    db.session.flush()
    for dim, entry in scores.items():
        db.session.add(DimensionScore(
            profile_id=profile.id,
            dimension=dim,
            score=entry["score"],
            confidence=entry["confidence"],
        ))
    PersonaProfile.query.filter(
        PersonaProfile.user_id == user.id,
        PersonaProfile.id != profile.id,
    ).update({"is_active_presentation": False})
    db.session.commit()

    return jsonify({
        "ok": True,
        "preset": preset.slug,
        "stance": stance,
        "profile_version": version,
        "presentation": presentation,
        "dimensions": scores,
    }), 201


@dashboard_bp.route("/persona/presentation", methods=["GET"])
def get_presentation():
    user, err = _require_user()
    if err:
        return err
    return jsonify({
        "presentation": user.jax_presentation,
        "presentation_detail": user.jax_presentation_detail,
        "options": list(PRESENTATIONS),
        "note": "Your choice, always. Jax never guesses this from your answers.",
    })


@dashboard_bp.route("/persona/presentation", methods=["PUT"])
def set_presentation():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    value = data.get("presentation")
    if value not in PRESENTATIONS:
        return jsonify({
            "error": "presentation must be one of: " + ", ".join(PRESENTATIONS)
        }), 400
    detail = data.get("presentation_detail")
    if value == "self-describe":
        if not isinstance(detail, str) or not detail.strip() or len(detail.strip()) > 120:
            return jsonify({
                "error": "Say it in your own words (up to 120 characters)."
            }), 400
        detail = detail.strip()
    else:
        # Free text belongs to the self-describe choice only; picking a
        # listed identity clears any earlier self-description.
        detail = None
    user.jax_presentation = value
    user.jax_presentation_detail = detail
    # Mirror onto every live profile so the Jax on screen changes with
    # the choice, whichever stance is showing.
    PersonaProfile.query.filter_by(user_id=user.id, archived=False).update(
        {"presentation": value}
    )
    db.session.commit()
    return jsonify({
        "presentation": value,
        "presentation_detail": detail,
        "options": list(PRESENTATIONS),
    })


def _appearance_json(user):
    body = {
        field: getattr(user, field)
        for field in APPEARANCE_FIELDS if field != "eye_color"
    }
    left, right = user.eye_color_left, user.eye_color_right
    # eye_color reads back only when both eyes match (matched-pair
    # convenience); the per-eye fields always carry the truth, and
    # heterochromia says plainly when the two eyes differ.
    body["eye_color"] = left if left == right else None
    body["eye_color_left"] = left
    body["eye_color_right"] = right
    body["heterochromia"] = left != right
    # Body & devices ride along as plain stored values (Add runs 2–5:
    # BODY_FIELDS now also carries dental, corrective eyewear, the
    # four prosthetic fields, the four amputation-level fields,
    # communication aid, hemiparesis, and facial droop; BOOLEAN_FIELDS
    # carries the opt-ins and the two limp arms).
    for field in BODY_FIELDS:
        body[field] = getattr(user, field)
    for field in BOOLEAN_FIELDS:
        body[field] = bool(getattr(user, field))
    # The extra-devices multi-select rides along as a plain list.
    body[EXTRA_DEVICES_FIELD] = list(user.extra_devices or [])
    return body


@dashboard_bp.route("/persona/appearance", methods=["GET"])
def get_appearance():
    user, err = _require_user()
    if err:
        return err
    return jsonify({
        "appearance": _appearance_json(user),
        "options": appearance_options(),
        "note": "Your choice, always. Real rabbit coats — pick the bunny "
                "that looks like you.",
    })


@dashboard_bp.route("/persona/appearance", methods=["PUT"])
def set_appearance():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    unknown = sorted(set(data) - set(ALL_APPEARANCE_FIELDS))
    if unknown:
        return jsonify({
            "error": "Unknown appearance field(s): " + ", ".join(unknown)
        }), 400
    if not data:
        return jsonify({
            "error": "Send at least one of: " + ", ".join(ALL_APPEARANCE_FIELDS)
        }), 400
    eye_slugs = ", ".join(slug for slug, _label in EYE_COLORS)
    served_options = appearance_options()
    for field, value in data.items():
        if field == EXTRA_DEVICES_FIELD:
            cleaned = clean_extra_devices(value)
            if cleaned is None:
                allowed = ", ".join(
                    option["value"]
                    for option in served_options[EXTRA_DEVICES_FIELD])
                return jsonify({
                    "error": f"{EXTRA_DEVICES_FIELD} must be a list "
                             f"drawn from: {allowed}"
                }), 400
            # Store the deduped list, first-seen order kept.
            data[field] = cleaned
        elif field == "eye_color" or field in EYE_SIDE_FIELDS:
            if not is_valid_eye(value):
                return jsonify({
                    "error": f"{field} must be one of: {eye_slugs}"
                }), 400
        elif field in BOOLEAN_FIELDS:
            if not isinstance(value, bool):
                return jsonify({
                    "error": f"{field} must be true or false"
                }), 400
        elif not is_valid(field, value):
            allowed = ", ".join(
                option["value"] for option in served_options[field])
            return jsonify({
                "error": f"{field} must be one of: {allowed}"
            }), 400
    for field, value in data.items():
        if field not in ("eye_color",) + EYE_SIDE_FIELDS:
            setattr(user, field, value)
    # Eyes: eye_color is the matched-pair convenience (sets both);
    # an explicit side in the same payload wins for its own side, and
    # a side sent alone leaves the other eye as it was.
    if "eye_color" in data:
        user.eye_color_left = data["eye_color"]
        user.eye_color_right = data["eye_color"]
    if "eye_color_left" in data:
        user.eye_color_left = data["eye_color_left"]
    if "eye_color_right" in data:
        user.eye_color_right = data["eye_color_right"]
    # Legacy mirror: the matched color, else the left eye.
    user.eye_color = user.eye_color_left
    db.session.commit()
    return jsonify({
        "appearance": _appearance_json(user),
        "options": appearance_options(),
    })


def _interest_json(row):
    return {"id": row.id, "kind": row.kind, "value": row.value, "weight": row.weight}


@dashboard_bp.route("/interests", methods=["GET"])
def list_interests():
    user, err = _require_user()
    if err:
        return err
    rows = (Interest.query.filter_by(user_id=user.id)
            .order_by(Interest.kind.asc(), Interest.id.asc()).all())
    return jsonify({"interests": [_interest_json(r) for r in rows]})


@dashboard_bp.route("/interests", methods=["POST"])
def add_interest():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    kind = data.get("kind")
    value = (data.get("value") or "").strip()
    if kind not in INTEREST_KINDS:
        return jsonify({
            "error": "kind must be one of: " + ", ".join(INTEREST_KINDS)
        }), 400
    if not value or len(value) > 255:
        return jsonify({"error": "value is required (up to 255 characters)."}), 400
    weight = data.get("weight", 1.0)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or weight <= 0:
        return jsonify({"error": "weight must be a positive number."}), 400

    existing = Interest.query.filter_by(
        user_id=user.id, kind=kind, value=value).first()
    if existing is not None:
        existing.weight = float(weight)
        db.session.commit()
        return jsonify({"interest": _interest_json(existing)}), 200

    row = Interest(user_id=user.id, kind=kind, value=value, weight=float(weight))
    db.session.add(row)
    db.session.commit()
    return jsonify({"interest": _interest_json(row)}), 201


@dashboard_bp.route("/interests/<int:interest_id>", methods=["DELETE"])
def remove_interest(interest_id):
    user, err = _require_user()
    if err:
        return err
    row = Interest.query.filter_by(id=interest_id, user_id=user.id).first()
    if row is None:
        return jsonify({"error": "That interest pick is not yours to remove."}), 404
    db.session.delete(row)
    db.session.commit()
    return jsonify({"ok": True})


@dashboard_bp.route("/heat", methods=["GET"])
def heat():
    """PLACEHOLDER heat — interest-fed lanes only.

    Sonja's heat spec (VISUAL-REVIEW.md): organized by category, weighted
    by the user's own most-used apps, never promoted for traffic. None of
    that data exists until accounts connect (Batch 3), so this returns
    the four category lanes with honest placeholder copy; the Topics lane
    carries the user's own interest picks and nothing invented.
    """
    user, err = _require_user()
    if err:
        return err
    locale = user.locale or "en"
    topics = (Interest.query.filter_by(user_id=user.id, kind="topic")
              .order_by(Interest.weight.desc(), Interest.id.asc()).all())

    def lane(key, items, empty_copy):
        return {
            "key": key,
            "label": t(f"heat.lane.{key}", locale),
            "status": "placeholder",
            "items": items,
            "empty_copy": empty_copy if not items else None,
        }

    return jsonify({
        "placeholder": True,
        "note": t("heat.placeholder.note", locale),
        "labels": {
            "trending": t("street.trending", locale),
            "high_engagement": t("street.high_engagement", locale),
        },
        "lanes": [
            lane("topics",
                 [{"label": row.value, "source": "interest_pick"}
                  for row in topics],
                 t("heat.empty.topics", locale)),
            lane("conversations", [], t("heat.empty.conversations", locale)),
            lane("groups", [], t("heat.empty.groups", locale)),
            lane("people", [], t("heat.empty.people", locale)),
        ],
    })


# ---------------------------------------------------------------------------
# Representation requests (Add run 3, Sonja Dec 23, 2026)
#
# A real place to ask: some devices are one-offs nobody can research in
# advance, and if a device or a representation isn't in the lists, the
# user can ask for it here. The request is stored, listed back to its
# owner with an honest status, and reviewable. Copy rule: no fake
# promises — a request is read and considered; its status says where
# it honestly stands.
# ---------------------------------------------------------------------------

REQUEST_CATEGORIES = {
    "assistive_device": "Assistive device",
    "representation": "Representation",
    "bug": "Bug report",
    "other": "Something else",
}

REQUEST_STATUSES = {
    "received": "Received",
    "in_review": "In review",
    "planned": "Planned",
    "added": "Added",
    "declined": "Declined",
}

REQUEST_TITLE_MAX = 120
REQUEST_DETAILS_MAX = 2000


def _request_json(row):
    return {
        "id": row.id,
        "category": row.category,
        "category_label": REQUEST_CATEGORIES.get(row.category, row.category),
        "title": row.title,
        "details": row.details,
        "status": row.status,
        "status_label": REQUEST_STATUSES.get(row.status, row.status),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _request_options():
    return {
        "categories": [
            {"value": slug, "label": label}
            for slug, label in REQUEST_CATEGORIES.items()
        ],
        "statuses": [
            {"value": slug, "label": label}
            for slug, label in REQUEST_STATUSES.items()
        ],
    }


@dashboard_bp.route("/representation-requests", methods=["GET"])
def list_representation_requests():
    user, err = _require_user()
    if err:
        return err
    rows = (RepresentationRequest.query.filter_by(user_id=user.id)
            .order_by(RepresentationRequest.id.desc()).all())
    return jsonify({
        "requests": [_request_json(r) for r in rows],
        **_request_options(),
    })


@dashboard_bp.route("/representation-requests", methods=["POST"])
def create_representation_request():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    category = data.get("category")
    if category not in REQUEST_CATEGORIES:
        return jsonify({
            "error": "category must be one of: "
                     + ", ".join(REQUEST_CATEGORIES)
        }), 400
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "Give your request a title."}), 400
    title = title.strip()
    if len(title) > REQUEST_TITLE_MAX:
        return jsonify({
            "error": f"title must be up to {REQUEST_TITLE_MAX} characters."
        }), 400
    details = data.get("details") or ""
    if not isinstance(details, str):
        return jsonify({"error": "details must be text."}), 400
    details = details.strip()
    if len(details) > REQUEST_DETAILS_MAX:
        return jsonify({
            "error": f"details must be up to {REQUEST_DETAILS_MAX} characters."
        }), 400
    row = RepresentationRequest(
        user_id=user.id, category=category, title=title, details=details,
    )
    db.session.add(row)
    db.session.commit()
    return jsonify({"request": _request_json(row)}), 201
