"""Quiz engine API — Batch 1.

Endpoints (all authenticated, session auth from Batch 0):
  POST /quiz/runs          start a run: pick a stance, get its explainer
                           tooltip + intro + disclaimer (served as data).
  GET  /quiz/next-items    adaptive batch of unanswered items for a stance.
  POST /quiz/answers       append-only answer submission.
  GET  /quiz/profile       per-stance dimension scores + confidence.

Hard rules honored here (BATCH1-CHECKPOINT):
- It is a quiz. The word for what this is never changes.
- No set number of questions; no lock-in gate anywhere.
- Answers are per-user PERMANENT: an item answered in any run is never
  served again and can never be answered twice.
- Consistency-pair partners never share a batch, and never appear in
  adjacent batches for the same user + stance.
- The 16+ age gate is re-checked at run start (defense in depth — the
  registration gate is the first wall, this is the second).
"""
from flask import Blueprint, jsonify, request

from ..age_gate import age_tier
from ..auth import current_user
from ..extensions import db
from ..i18n import t
from ..models import QuizAnswer, QuizItem
from .copy import DISCLAIMER, INTRO, STANCE_COPY, STANCES, confidence_label
from .persona import form_persona_version
from .scoring import PROFILE_FORM_THRESHOLD, compute_scores, humor_style, behavior_hints

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")

DEFAULT_BATCH_SIZE = 5
MAX_BATCH_SIZE = 10

# Last batch served per (user_id, stance) — used only to keep consistency
# pairs out of adjacent batches. In-process by design for v1; the pair
# rule is a spacing nicety, not a security boundary.
_last_served = {}


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


def _valid_stance(raw):
    return raw if raw in STANCES else None


def _item_text(item, locale):
    """Locale data wins when a translation exists; the item's stored
    English source string is the fallback (i18n: language is data)."""
    localized = t(item.text_key, locale)
    return localized if localized != item.text_key else item.text


@quiz_bp.route("/runs", methods=["POST"])
def start_run():
    user, err = _require_user()
    if err:
        return err
    if age_tier(user.date_of_birth) == "under":
        return jsonify({
            "error": "You must be at least 16 to use DD's - Social Hoppa'."
        }), 403

    data = request.get_json(silent=True) or {}
    stance = _valid_stance(data.get("stance"))
    if stance is None:
        return jsonify({
            "error": "Pick a stance for this run.",
            "stances": [
                {"stance": s, "label": STANCE_COPY[s]["label"],
                 "tooltip": STANCE_COPY[s]["tooltip"]}
                for s in STANCES
            ],
        }), 400

    copy = STANCE_COPY[stance]
    return jsonify({
        "stance": stance,
        "label": copy["label"],
        "tooltip": copy["tooltip"],
        "intro": INTRO,
        "disclaimer": DISCLAIMER,
        "scale": {
            "min": 1,
            "max": 5,
            "prompt": "How much is this like you?",
            "labels": {
                "1": "Not like me",
                "2": "A little like me",
                "3": "Somewhat like me",
                "4": "A lot like me",
                "5": "Exactly like me",
            },
        },
        "note": "Answer as many or as few as you like — Jax sharpens as you go.",
    }), 201


@quiz_bp.route("/next-items", methods=["GET"])
def next_items():
    user, err = _require_user()
    if err:
        return err
    stance = _valid_stance(request.args.get("stance"))
    if stance is None:
        return jsonify({"error": "A valid stance is required."}), 400
    try:
        batch_size = int(request.args.get("count", DEFAULT_BATCH_SIZE))
    except ValueError:
        batch_size = DEFAULT_BATCH_SIZE
    batch_size = max(1, min(batch_size, MAX_BATCH_SIZE))

    answered_ids = {
        row.item_id
        for row in QuizAnswer.query.filter_by(user_id=user.id).all()
    }
    scores = compute_scores(user.id, stance)

    # Adaptive order (PLAN.md §1.5/§2): dimensions with the least
    # confidence get served first; within a dimension, the
    # highest-information unanswered items go first.
    dim_order = sorted(
        scores.keys(),
        key=lambda d: (scores[d]["confidence"], scores[d]["answers"], d),
    )
    candidates = {}
    for dim in dim_order:
        candidates[dim] = [
            item for item in QuizItem.query.filter_by(dimension=dim, active=True)
            .order_by(QuizItem.information_rank.desc(), QuizItem.id.asc())
            .all()
            if item.id not in answered_ids
        ]

    previous_batch = set(_last_served.get((user.id, stance), []))
    batch, in_batch = [], set()

    def _pair_blocked(item):
        if not item.pair_group:
            return False
        partners = {
            row.id for row in QuizItem.query.filter_by(pair_group=item.pair_group).all()
        } - {item.id}
        return bool(partners & (in_batch | previous_batch))

    # Round-robin across least-certain dimensions until the batch fills.
    progressed = True
    while len(batch) < batch_size and progressed:
        progressed = False
        for dim in dim_order:
            if len(batch) >= batch_size:
                break
            pool = candidates[dim]
            while pool:
                item = pool.pop(0)
                if _pair_blocked(item):
                    continue  # partner too close; try the next item here
                batch.append(item)
                in_batch.add(item.id)
                progressed = True
                break

    _last_served[(user.id, stance)] = [item.id for item in batch]

    return jsonify({
        "stance": stance,
        "items": [
            {
                "id": item.id,
                "text": _item_text(item, user.locale),
                "text_key": item.text_key,
                "dimension": item.dimension,
                "style": item.style,
            }
            for item in batch
        ],
    })


@quiz_bp.route("/answers", methods=["POST"])
def submit_answer():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    stance = _valid_stance(data.get("stance"))
    if stance is None:
        return jsonify({"error": "A valid stance is required."}), 400

    item = db.session.get(QuizItem, data.get("item_id") or -1)
    if item is None or not item.active:
        return jsonify({"error": "That question is not available."}), 404

    raw = data.get("response")
    try:
        response = int(raw)
    except (TypeError, ValueError):
        return jsonify({"error": "Answer on the 1–5 scale."}), 400
    if not 1 <= response <= 5:
        return jsonify({"error": "Answer on the 1–5 scale."}), 400

    existing = QuizAnswer.query.filter_by(user_id=user.id, item_id=item.id).first()
    if existing is not None:
        return jsonify({
            "error": "You already answered that one — Jax keeps every answer."
        }), 409

    db.session.add(QuizAnswer(
        user_id=user.id, item_id=item.id, stance=stance, response=str(response),
    ))
    db.session.commit()

    profile = form_persona_version(user.id, stance)
    total = QuizAnswer.query.filter_by(user_id=user.id, stance=stance).count()
    return jsonify({
        "ok": True,
        "stance": stance,
        "answers_for_stance": total,
        "profile_formed": total >= PROFILE_FORM_THRESHOLD,
        "profile_version": profile.version if profile else None,
    }), 201


@quiz_bp.route("/profile", methods=["GET"])
def profile():
    user, err = _require_user()
    if err:
        return err
    stance = _valid_stance(request.args.get("stance"))
    if stance is None:
        return jsonify({"error": "A valid stance is required."}), 400

    scores = compute_scores(user.id, stance)
    total = QuizAnswer.query.filter_by(user_id=user.id, stance=stance).count()
    from ..models import PersonaProfile
    latest = (
        PersonaProfile.query.filter_by(user_id=user.id, stance=stance)
        .order_by(PersonaProfile.version.desc())
        .first()
    )
    return jsonify({
        "stance": stance,
        "label": STANCE_COPY[stance]["label"],
        "answers": total,
        "formed": total >= PROFILE_FORM_THRESHOLD,
        "profile_version": latest.version if latest else None,
        "dimensions": {
            dim: {
                "score": entry["score"],
                "confidence": entry["confidence"],
                "confidence_label": confidence_label(entry["confidence"]),
                "answers": entry["answers"],
            }
            for dim, entry in scores.items()
        },
        "behavior_hints": (
            latest.behavior_hints if latest
            else behavior_hints(scores, humor_style(user.id, stance))
        ),
    })
