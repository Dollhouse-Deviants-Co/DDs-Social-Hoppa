"""Composer API (Batch 4 — Composer, scheduling, Jax drafts).

Endpoints (all authenticated):
  POST   /composer/drafts                  create a draft (The Lab)
  GET    /composer/drafts                  my drafts
  GET    /composer/drafts/<id>             one draft + its suggestions
  PUT    /composer/drafts/<id>             edit (only while a draft)
  DELETE /composer/drafts/<id>             discard
  POST   /composer/drafts/<id>/approve     explicit user approval
  POST   /composer/drafts/<id>/schedule    schedule an APPROVED draft
  POST   /composer/drafts/<id>/unschedule  back to approved
  POST   /composer/drafts/<id>/send        send now (approved only)
  GET    /composer/calendar?from&to        scheduled items in range
  POST   /composer/suggest                 Jax draft suggestions
  POST   /composer/suggestions/<id>/pick   load a suggestion's text
                                           into its draft
  POST   /composer/suggestions/<id>/reject pass on a suggestion

Approval gate (PLAN.md §3.2 — Jax proposes, the user disposes): a
draft's status machine is draft -> approved -> (scheduled) -> sending
-> sent|failed, and the ONLY paths into sending check approved_at,
which is set by the user's own approve action and nothing else. There
is no route from an unapproved draft to a platform.

Jax suggestions are TEMPLATE composition driven by the active
persona's stored behavior hints (PLAN.md §3.2) and, when a preset
formed that persona, its voice pack. No LLM calls, no external APIs —
Jax is template-trained by design (locked scope).

Sending goes through the Batch 3 provider interface. A draft aimed at
several apps reports its outcome PER PLATFORM (platform_posts rows +
the send result); the draft-level status is "sent" only when every
target sent, "failed" otherwise, with the per-platform rows carrying
the un-collapsed truth.
"""
import re
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, has_app_context, jsonify, request

from .auth import current_user
from .extensions import db
from .models import (
    DimensionScore,
    DraftSuggestion,
    InboxItem,
    PersonaProfile,
    PlatformCapability,
    PlatformPost,
    Post,
    Preset,
    ScheduledPost,
    SocialAccount,
    utcnow,
)
from .platforms import providers as providers_mod
from .sync_engine import extract_topics

composer_bp = Blueprint("composer", __name__)

DRAFT_STATUSES = ("draft", "approved", "scheduled", "sending", "sent", "failed")
KNOWN_PLATFORMS = {s["platform"] for s in providers_mod.SURFACES} | {"fake"}


def _require_user():
    user = current_user()
    if user is None:
        return None, (jsonify({"error": "Not logged in."}), 401)
    return user, None


def _app_config():
    return current_app.config if has_app_context() else None


# ---------------------------------------------------------------------------
# Draft serialization + validation
# ---------------------------------------------------------------------------

def _active_schedule(post_id):
    return (ScheduledPost.query
            .filter_by(post_id=post_id, status="scheduled")
            .order_by(ScheduledPost.id.desc()).first())


def _draft_json(user, post, include_suggestions=False):
    reply = None
    if post.reply_to_inbox_item_id:
        item = db.session.get(InboxItem, post.reply_to_inbox_item_id)
        if item is not None:
            reply = {
                "inbox_item_id": item.id,
                "platform": item.platform,
                "platform_item_id": item.platform_item_id,
                "author_handle": item.author_handle,
                "author_display_name": item.author_display_name,
            }
    account_platforms = {
        a.id: a.platform
        for a in SocialAccount.query.filter_by(user_id=user.id).all()
    }
    platform_posts = []
    for row in (PlatformPost.query.filter_by(post_id=post.id)
                .order_by(PlatformPost.id.asc()).all()):
        platform_posts.append({
            "platform": account_platforms.get(row.social_account_id),
            "platform_post_id": row.platform_post_id,
            "status": row.status,
            "error": row.error,
            "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        })
    schedule = _active_schedule(post.id)
    data = {
        "id": post.id,
        "body": post.body,
        "media": post.media or [],
        "platforms": post.target_platforms or [],
        "status": post.status,
        "approved_at": post.approved_at.isoformat() if post.approved_at else None,
        "reply_to": reply,
        "scheduled_for": (schedule.scheduled_for.isoformat()
                          if schedule is not None else None),
        "created_at": post.created_at.isoformat() if post.created_at else None,
        "platform_posts": platform_posts,
        "char_limits": {p: providers_mod.char_limit(p)
                        for p in (post.target_platforms or [])},
    }
    if include_suggestions:
        data["suggestions"] = [
            _suggestion_json(s) for s in
            (DraftSuggestion.query.filter_by(post_id=post.id)
             .order_by(DraftSuggestion.id.asc()).all())
        ]
    return data


def _suggestion_json(row):
    return {
        "id": row.id,
        "kind": row.kind,
        "body": row.body,
        "rationale": row.rationale or {},
        "status": row.status,
        "draft_id": row.post_id,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _validate_payload(user, body, platforms, reply_to_id, require_platforms=True):
    """Shared create/edit/approve validation. Returns
    (error_tuple_or_None, reply_item_or_None)."""
    if not isinstance(body, str) or not body.strip():
        return (jsonify({
            "error": "Write something first — an empty draft has "
                     "nothing to send."}), 400), None
    if platforms is None:
        platforms = []
    if not isinstance(platforms, list) or not all(
            isinstance(p, str) for p in platforms):
        return (jsonify({
            "error": "Platforms must be a list of app names."}), 400), None
    if require_platforms and not platforms:
        return (jsonify({
            "error": "Pick at least one app to post to."}), 400), None
    for platform in platforms:
        if platform not in KNOWN_PLATFORMS:
            return (jsonify({
                "error": f"Unknown app: {platform}."}), 400), None
        capability = PlatformCapability.query.filter_by(
            platform=platform).first()
        if capability is not None and not capability.can_post:
            return (jsonify({
                "error": f"{platform} does not grant posting, so a "
                         "draft cannot target it."}), 400), None
    if platforms:
        strictest = min(platforms, key=providers_mod.char_limit)
        limit = providers_mod.char_limit(strictest)
        if len(body) > limit:
            return (jsonify({
                "error": f"That draft is {len(body)} characters — "
                         f"{strictest} caps posts at {limit}. Trim it "
                         "or drop that app."}), 400), None
    reply_item = None
    if reply_to_id is not None:
        reply_item = InboxItem.query.filter_by(
            id=reply_to_id, user_id=user.id).first()
        if reply_item is None:
            return (jsonify({
                "error": "That reply target is not in your inbox."}),
                400), None
    return None, reply_item


def _get_draft(user, draft_id):
    return Post.query.filter_by(
        id=draft_id, user_id=user.id, source="composer").first()


# ---------------------------------------------------------------------------
# Draft CRUD
# ---------------------------------------------------------------------------

@composer_bp.route("/composer/drafts", methods=["POST"])
def create_draft():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    body = data.get("body", "")
    platforms = data.get("platforms") or []
    reply_to_id = data.get("reply_to_inbox_item_id")
    error, reply_item = _validate_payload(user, body, platforms, reply_to_id)
    if error:
        return error
    post = Post(
        user_id=user.id, body=body, media=data.get("media") or [],
        source="composer", status="draft",
        target_platforms=list(platforms),
        reply_to_inbox_item_id=reply_item.id if reply_item else None,
    )
    db.session.add(post)
    db.session.commit()
    return jsonify({"draft": _draft_json(user, post)}), 201


@composer_bp.route("/composer/drafts", methods=["GET"])
def list_drafts():
    user, err = _require_user()
    if err:
        return err
    rows = (Post.query.filter_by(user_id=user.id, source="composer")
            .order_by(Post.id.desc()).all())
    return jsonify({"drafts": [_draft_json(user, r) for r in rows]})


@composer_bp.route("/composer/drafts/<int:draft_id>", methods=["GET"])
def get_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    return jsonify({"draft": _draft_json(user, post, include_suggestions=True)})


@composer_bp.route("/composer/drafts/<int:draft_id>", methods=["PUT"])
def edit_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status != "draft":
        return jsonify({
            "error": f"A draft can only be edited while it is a draft — "
                     f"this one is {post.status}."}), 409
    data = request.get_json(silent=True) or {}
    body = data.get("body", post.body)
    platforms = data.get("platforms", post.target_platforms or [])
    reply_to_id = data.get("reply_to_inbox_item_id",
                           post.reply_to_inbox_item_id)
    error, reply_item = _validate_payload(user, body, platforms, reply_to_id)
    if error:
        return error
    post.body = body
    post.target_platforms = list(platforms)
    post.reply_to_inbox_item_id = reply_item.id if reply_item else None
    if "media" in data:
        post.media = data.get("media") or []
    db.session.commit()
    return jsonify({"draft": _draft_json(user, post)})


@composer_bp.route("/composer/drafts/<int:draft_id>", methods=["DELETE"])
def discard_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status in ("sending", "sent"):
        return jsonify({
            "error": f"A {post.status} draft is part of your post "
                     "history and cannot be discarded from The Lab."}), 409
    for row in ScheduledPost.query.filter_by(post_id=post.id).all():
        db.session.delete(row)
    for row in PlatformPost.query.filter_by(post_id=post.id).all():
        db.session.delete(row)
    for row in DraftSuggestion.query.filter_by(post_id=post.id).all():
        db.session.delete(row)
    db.session.delete(post)
    db.session.commit()
    return jsonify({"ok": True, "discarded": draft_id})


# ---------------------------------------------------------------------------
# Approval + scheduling
# ---------------------------------------------------------------------------

@composer_bp.route("/composer/drafts/<int:draft_id>/approve", methods=["POST"])
def approve_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status == "approved":
        return jsonify({"draft": _draft_json(user, post)})
    if post.status != "draft":
        return jsonify({
            "error": f"Only a draft can be approved — this one is "
                     f"{post.status}."}), 409
    # Approval is the last gate before a send can exist, so the draft
    # must be sendable as approved: real text, real targets, in limits.
    error, _ = _validate_payload(
        user, post.body, post.target_platforms or [],
        post.reply_to_inbox_item_id)
    if error:
        return error
    post.status = "approved"
    post.approved_at = utcnow()
    db.session.commit()
    return jsonify({"draft": _draft_json(user, post)})


def _parse_datetime(raw):
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


@composer_bp.route("/composer/drafts/<int:draft_id>/schedule", methods=["POST"])
def schedule_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status != "approved":
        return jsonify({
            "error": "Approve the draft first — scheduling is a send "
                     "decision, and nothing sends unapproved."}), 409
    data = request.get_json(silent=True) or {}
    when = _parse_datetime(data.get("scheduled_for"))
    if when is None:
        return jsonify({
            "error": "scheduled_for must be an ISO date and time."}), 400
    if when <= utcnow():
        return jsonify({
            "error": "Pick a time in the future — that one has "
                     "already gone by."}), 400
    existing = _active_schedule(post.id)
    if existing is not None:
        existing.status = "cancelled"
    db.session.add(ScheduledPost(
        post_id=post.id, scheduled_for=when, status="scheduled"))
    post.status = "scheduled"
    db.session.commit()
    return jsonify({"draft": _draft_json(user, post)})


@composer_bp.route("/composer/drafts/<int:draft_id>/unschedule", methods=["POST"])
def unschedule_draft(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status != "scheduled":
        return jsonify({
            "error": f"Only a scheduled draft can be unscheduled — "
                     f"this one is {post.status}."}), 409
    active = _active_schedule(post.id)
    if active is not None:
        active.status = "cancelled"
    post.status = "approved"
    db.session.commit()
    return jsonify({"draft": _draft_json(user, post)})


@composer_bp.route("/composer/calendar", methods=["GET"])
def calendar():
    user, err = _require_user()
    if err:
        return err
    now = utcnow()
    start = _parse_datetime(request.args.get("from")) or (now - timedelta(days=7))
    end = _parse_datetime(request.args.get("to")) or (now + timedelta(days=30))
    if request.args.get("from") and _parse_datetime(request.args.get("from")) is None:
        return jsonify({"error": "from must be an ISO date and time."}), 400
    if request.args.get("to") and _parse_datetime(request.args.get("to")) is None:
        return jsonify({"error": "to must be an ISO date and time."}), 400
    rows = (ScheduledPost.query.join(Post, ScheduledPost.post_id == Post.id)
            .filter(Post.user_id == user.id,
                    ScheduledPost.status != "cancelled",
                    ScheduledPost.scheduled_for >= start,
                    ScheduledPost.scheduled_for <= end)
            .order_by(ScheduledPost.scheduled_for.asc()).all())
    items = []
    for row in rows:
        post = db.session.get(Post, row.post_id)
        items.append({
            "draft_id": row.post_id,
            "body": post.body if post else "",
            "platforms": (post.target_platforms or []) if post else [],
            "scheduled_for": row.scheduled_for.isoformat(),
            "status": row.status,
            "draft_status": post.status if post else None,
        })
    return jsonify({"items": items,
                    "from": start.isoformat(), "to": end.isoformat()})


# ---------------------------------------------------------------------------
# Sending — approval-gated, per-platform truth
# ---------------------------------------------------------------------------

def _send_to_platform(user, draft, platform, reply_item):
    """One target of a send. A platform_posts row is recorded whenever
    a real connected account exists to attempt through; a target with
    no connected account reports its failure in the send result only
    (there is no account to hang a truthful row on)."""
    account = (SocialAccount.query
               .filter_by(user_id=user.id, platform=platform,
                          status="connected")
               .order_by(SocialAccount.id.asc()).first())
    if account is None:
        return {"platform": platform, "ok": False, "platform_post_id": None,
                "error": "That app is not connected, so nothing went "
                         "there.", "demo": False}
    provider = providers_mod.get_provider(platform, _app_config())
    demo = bool(getattr(provider, "demo", False)) if provider else platform == "fake"
    error = None
    platform_post_id = None
    if provider is None:
        error = "That app's connector is not available, so nothing went there."
    else:
        capability = PlatformCapability.query.filter_by(
            platform=platform).first()
        if capability is not None and not capability.can_post:
            error = "That app does not grant posting, so nothing went there."
        else:
            try:
                reply_pid = None
                if reply_item is not None and reply_item.platform == platform:
                    reply_pid = reply_item.platform_item_id
                outcome = provider.post(account, draft.body, reply_pid)
                platform_post_id = outcome.get("platform_post_id")
                demo = bool(outcome.get("demo", demo))
            except Exception as exc:  # provider said no — record its words
                error = (str(exc) or exc.__class__.__name__)[:500]
    db.session.add(PlatformPost(
        post_id=draft.id, social_account_id=account.id,
        platform_post_id=platform_post_id,
        status="sent" if error is None else "failed",
        error=error,
        sent_at=utcnow() if error is None else None))
    db.session.flush()
    return {"platform": platform, "ok": error is None,
            "platform_post_id": platform_post_id, "error": error,
            "demo": demo}


def send_draft(user, draft):
    """Send an APPROVED draft to every target platform.

    The gate: approved_at must be set. It is set only by the approve
    endpoint (the user's explicit action), so no caller of this
    function — the send endpoint or the scheduler — can move an
    unapproved draft onto a platform.
    """
    if draft.approved_at is None:
        return {"draft_id": draft.id, "ok": False, "partial": False,
                "error": "This draft was never approved — nothing sent.",
                "results": []}
    draft.status = "sending"
    db.session.commit()
    reply_item = None
    if draft.reply_to_inbox_item_id:
        reply_item = db.session.get(InboxItem, draft.reply_to_inbox_item_id)
    results = [_send_to_platform(user, draft, platform, reply_item)
               for platform in (draft.target_platforms or [])]
    sent_count = sum(1 for r in results if r["ok"])
    draft.status = "sent" if results and sent_count == len(results) else "failed"
    db.session.commit()
    return {"draft_id": draft.id, "ok": draft.status == "sent",
            "partial": 0 < sent_count < len(results), "results": results}


@composer_bp.route("/composer/drafts/<int:draft_id>/send", methods=["POST"])
def send_now(draft_id):
    user, err = _require_user()
    if err:
        return err
    post = _get_draft(user, draft_id)
    if post is None:
        return jsonify({"error": "That draft is not in your Lab."}), 404
    if post.status != "approved":
        return jsonify({
            "error": f"Only an approved draft can send — this one is "
                     f"{post.status}. Approve it first; nothing sends "
                     "unapproved."}), 409
    result = send_draft(user, post)
    return jsonify({"draft": _draft_json(user, post), "send": result})


def process_due_posts(now=None):
    """Scheduler pass: send every draft whose approved schedule is due.

    Only drafts that are BOTH approved (approved_at set by the user's
    own approve action) and status "scheduled" with a due
    scheduled_posts row are touched — an approved-but-unscheduled
    draft, a scheduled draft whose approval record is missing, and
    anything not yet due are all left exactly as they are. Returns one
    result dict per draft sent.
    """
    now = now or utcnow()
    due = (ScheduledPost.query
           .filter_by(status="scheduled")
           .filter(ScheduledPost.scheduled_for <= now)
           .order_by(ScheduledPost.scheduled_for.asc()).all())
    results = []
    for row in due:
        draft = db.session.get(Post, row.post_id)
        if draft is None or draft.source != "composer":
            continue
        if draft.status != "scheduled" or draft.approved_at is None:
            continue
        from .models import User
        owner = db.session.get(User, draft.user_id)
        if owner is None:
            continue
        result = send_draft(owner, draft)
        row.status = "sent" if result["ok"] else "failed"
        db.session.commit()
        results.append(result)
    return results


# ---------------------------------------------------------------------------
# Jax draft suggestions — template composition from the persona's
# stored behavior hints (PLAN.md §3.2). No LLM, no external calls.
# ---------------------------------------------------------------------------

NO_PERSONA_NOTE = (
    "Jax is still a sketch — no formed persona yet, so these are "
    "neutral drafts. Train Jax with the quiz or start from a preset, "
    "and the suggestions sharpen into your voice."
)

_HEATED_WORDS = {
    "stupid", "idiot", "pathetic", "ridiculous", "unbelievable",
    "wrong", "hate", "lies", "lying", "scam", "fraud", "trash",
    "worst", "angry", "furious", "shut", "disgrace", "shameful",
}

_HUMOR_CLOSERS = {
    "dry": "Anyway, that's the post.",
    "playful": "You know the vibes.",
    "sarcastic": "Groundbreaking stuff, I know.",
    "wholesome": "Hope it brightens your corner a little.",
}


def _looks_heated(text):
    """Cheap, honest heuristic for a heated incoming message: raised
    voice (caps, exclamation) plus hot words. It only ever ADDS a
    calmer alternative draft — it never blocks or edits anything."""
    if not text:
        return False
    words = re.findall(r"[A-Za-z']+", text)
    caps = sum(1 for w in words if len(w) > 2 and w.isupper())
    hits = sum(1 for w in words if w.lower() in _HEATED_WORDS)
    bangs = text.count("!")
    return bangs >= 2 or caps >= 2 or hits >= 2 or (hits >= 1 and bangs >= 1)


def _persona_context(user):
    """The user's ACTIVE persona: profile, its stored behavior hints,
    the preset that formed it (when one did), and the humor style.
    Returns (profile, hints, preset, humor_style); profile is None
    when no persona has formed yet."""
    profile = (PersonaProfile.query
               .filter_by(user_id=user.id, is_active_presentation=True,
                          archived=False)
               .order_by(PersonaProfile.id.desc()).first())
    if profile is None:
        return None, {}, None, None
    hints = profile.behavior_hints or {}
    preset = None
    if profile.preset_slug:
        preset = Preset.query.filter_by(slug=profile.preset_slug).first()
    humor = hints.get("humor_style")
    if humor is None and preset is not None:
        humor = (preset.voice_pack or {}).get("humor_style")
    return profile, hints, preset, humor


def _band(hints, dim):
    return (hints.get(dim) or {}).get("band", "unknown")


def _join(parts):
    return " ".join(p.strip() for p in parts if p and p.strip())


def _humor_close(bands, humor_style, used):
    if humor_style and _band(bands, "humor") != "low":
        closer = _HUMOR_CLOSERS.get(humor_style)
        if closer:
            used.append("humor")
            return closer
    return None


def _reply_standard(ctx, bands, humor_style):
    name = ctx["author_name"]
    used = []
    parts = []
    if _band(bands, "warmth") == "high":
        parts.append(f"Thanks for saying this, {name} — I appreciate you.")
        used.append("warmth")
    elif _band(bands, "warmth") == "low":
        parts.append(f"Heard, {name}.")
    else:
        parts.append(f"{name} — this one landed.")
    if _band(bands, "boldness") == "high":
        parts.append("Saying it plain: more of this, please.")
        used.append("boldness")
    elif ctx.get("topic"):
        parts.append(f"The {ctx['topic']} conversation is better with this in it.")
    else:
        parts.append("This is the kind of post I stop scrolling for.")
    if _band(bands, "community_focus") == "high":
        parts.append("Boosting it for our corner of the internet.")
        used.append("community_focus")
    if _band(bands, "straightness") == "high" and ctx.get("author_handle"):
        parts.append(f"Credit where it's due — this one's @{ctx['author_handle']}'s.")
        used.append("straightness")
    closer = _humor_close(bands, humor_style, used)
    if closer:
        parts.append(closer)
    return _join(parts), used


def _reply_angle(ctx, bands):
    name = ctx["author_name"]
    if _band(bands, "curiosity") == "high":
        question = (f"what got you into {ctx['topic']}?"
                    if ctx.get("topic")
                    else "what would you tell someone just finding this?")
        return f"{name} — honest question: {question}", ["curiosity"]
    if _band(bands, "community_focus") == "high":
        return (f"Boosting this one for the folks who need to see it — "
                f"take it from {name}."), ["community_focus"]
    return f"Co-signing this, {name}. Every word.", []


def _topic_standard(ctx, bands, humor_style):
    topic = ctx["topic"]
    used = []
    parts = []
    if _band(bands, "community_focus") == "high":
        parts.append(f"Our {topic} corner, checking in:")
        used.append("community_focus")
    elif _band(bands, "boldness") == "high":
        parts.append(f"A {topic} post, because the timeline could use more of it.")
        used.append("boldness")
    else:
        parts.append(f"Thinking about {topic} again today.")
    if _band(bands, "warmth") == "high":
        parts.append("Appreciate everyone who's been riding along for this one.")
        used.append("warmth")
    if _band(bands, "straightness") == "high":
        parts.append("No hype — just saying what's true.")
        used.append("straightness")
    if _band(bands, "drive") == "high":
        parts.append("Part one of a few — part two lands tomorrow.")
        used.append("drive")
    closer = _humor_close(bands, humor_style, used)
    if closer:
        parts.append(closer)
    return _join(parts), used


def _topic_angle(ctx, bands):
    topic = ctx["topic"]
    if _band(bands, "curiosity") == "high":
        return (f"Genuine question for the {topic} folks: what's the one "
                "thing you wish more people understood about it?"), ["curiosity"]
    return (f"Short version: {topic} matters more than the timeline "
            "admits."), []


def _prompt_standard(ctx, bands, humor_style):
    seed = ctx["seed"].strip()
    if seed and seed[-1] not in ".!?":
        seed += "."
    used = []
    parts = [seed]
    if _band(bands, "warmth") == "high":
        parts.append("Appreciate everyone who's here for it.")
        used.append("warmth")
    if _band(bands, "drive") == "high":
        parts.append("More on this tomorrow.")
        used.append("drive")
    if _band(bands, "boldness") == "high":
        used.append("boldness")
    closer = _humor_close(bands, humor_style, used)
    if closer:
        parts.append(closer)
    return _join(parts), used


def _prompt_angle(ctx, bands):
    seed = ctx["seed"].strip()
    if seed and seed[-1] not in ".!?":
        seed += "."
    if _band(bands, "community_focus") == "high":
        return seed + " Pass it on if it hits.", ["community_focus"]
    return seed + " Genuine question — what do you all think?", (
        ["curiosity"] if _band(bands, "curiosity") == "high" else [])


def _neutral_suggestions(ctx):
    """No formed persona: plain, honest templates, no shaping claimed."""
    if ctx["type"] == "reply":
        name = ctx["author_name"]
        return [
            {"body": f"Thanks for this, {name} — appreciate you posting it.",
             "variant": "standard", "hints_used": []},
            {"body": f"{name} — curious: what would you tell someone "
                     "just finding this?",
             "variant": "angle", "hints_used": []},
        ]
    if ctx["type"] == "topic":
        return [
            {"body": f"Thinking about {ctx['topic']} today — more soon.",
             "variant": "standard", "hints_used": []},
            {"body": f"Genuine question for the {ctx['topic']} folks: "
                     "what's the one thing you wish more people "
                     "understood about it?",
             "variant": "angle", "hints_used": []},
        ]
    seed = ctx["seed"].strip()
    if seed and seed[-1] not in ".!?":
        seed += "."
    return [
        {"body": seed, "variant": "standard", "hints_used": []},
        {"body": seed + " What do you all think?",
         "variant": "angle", "hints_used": []},
    ]


def _generate_suggestions(ctx, formed, hints, preset, humor_style, limit):
    """Compose 2–3 persona-shaped variants. Returns suggestion dicts
    with body / variant / rationale. Standard always comes first —
    it becomes the created draft's starting text."""
    if not formed:
        raw = _neutral_suggestions(ctx)
        for entry in raw:
            entry["rationale"] = {"variant": entry["variant"],
                                  "hints_used": [], "preset": None,
                                  "humor_style": None, "formed": False}
        return _fit_to_limit(raw, limit)

    bands = hints
    # A preset voice pack that speaks in "we" (the Strategist's pack
    # says so in its own words) frames drafts as community framing.
    if preset is not None:
        communication = (preset.voice_pack or {}).get("communication", "")
        if "'we'" in communication and _band(bands, "community_focus") == "unknown":
            bands = dict(bands)
            bands["community_focus"] = {"band": "high"}

    if ctx["type"] == "reply":
        standard_body, standard_used = _reply_standard(ctx, bands, humor_style)
        angle_body, angle_used = _reply_angle(ctx, bands)
    elif ctx["type"] == "topic":
        standard_body, standard_used = _topic_standard(ctx, bands, humor_style)
        angle_body, angle_used = _topic_angle(ctx, bands)
    else:
        standard_body, standard_used = _prompt_standard(ctx, bands, humor_style)
        angle_body, angle_used = _prompt_angle(ctx, bands)

    raw = [{"body": standard_body, "variant": "standard",
            "hints_used": standard_used}]

    # The special slot: a cooling-off alternative when a steady Jax
    # meets a heated reply (§3.2), else the spicier variant a hot Jax
    # is allowed to offer — always as a draft, never auto-sent.
    special = None
    if (ctx["type"] == "reply" and ctx.get("heated")
            and _band(bands, "steadiness") == "high"):
        special = {
            "body": (f"Taking a breath before I answer this one. "
                     f"{ctx['author_name']} — I hear that you're heated, "
                     "and here's where I land: we can disagree without "
                     "it getting ugly, and I'd rather keep it that way."),
            "variant": "cooling_off", "hints_used": ["steadiness"],
            "note": "Send this version instead?",
        }
    elif _band(bands, "heat") == "high":
        if ctx["type"] == "reply":
            spicy = (f"Hot take, since we're saying it out loud: "
                     f"{ctx['author_name']}'s post is doing more work "
                     "than half the timeline today.")
        elif ctx["type"] == "topic":
            spicy = (f"Hot take: {ctx['topic']} deserves louder fans "
                     "and quieter critics.")
        else:
            seed = ctx["seed"].strip().rstrip(".!?")
            spicy = f"Hot take incoming: {seed}."
        special = {"body": spicy, "variant": "spicy", "hints_used": ["heat"]}
    if special is not None:
        raw.append(special)

    raw.append({"body": angle_body, "variant": "angle",
                "hints_used": angle_used})

    seen = set()
    out = []
    for entry in raw:
        if entry["body"] in seen:
            continue
        seen.add(entry["body"])
        rationale = {"variant": entry["variant"],
                     "hints_used": entry["hints_used"],
                     "preset": preset.slug if preset else None,
                     "humor_style": humor_style, "formed": True}
        if entry.get("note"):
            rationale["note"] = entry["note"]
        if ctx["type"] == "reply" and ctx.get("heated"):
            rationale["heated_context"] = True
        entry = {"body": entry["body"], "variant": entry["variant"],
                 "rationale": rationale}
        out.append(entry)
    return _fit_to_limit(out, limit)


def _fit_to_limit(suggestions, limit):
    if not limit:
        return suggestions
    fitting = [s for s in suggestions if len(s["body"]) <= limit]
    if fitting:
        return fitting
    shortest = min(suggestions, key=lambda s: len(s["body"]))
    shortest = dict(shortest)
    rationale = dict(shortest["rationale"])
    rationale["over_limit"] = True
    shortest["rationale"] = rationale
    return [shortest]


@composer_bp.route("/composer/suggest", methods=["POST"])
def suggest():
    user, err = _require_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    context = data.get("context") or {}
    ctype = context.get("type")
    if ctype is None:
        if context.get("inbox_item_id"):
            ctype = "reply"
        elif context.get("prompt"):
            ctype = "prompt"
        elif context.get("topic"):
            ctype = "topic"
    if ctype not in ("reply", "topic", "prompt"):
        return jsonify({
            "error": "Tell Jax what to draft: a reply, a topic, or "
                     "your own words to start from."}), 400

    platforms = data.get("platforms") or []
    if not isinstance(platforms, list) or not all(
            isinstance(p, str) for p in platforms):
        return jsonify({"error": "Platforms must be a list of app names."}), 400
    for platform in platforms:
        if platform not in KNOWN_PLATFORMS:
            return jsonify({"error": f"Unknown app: {platform}."}), 400

    ctx = {"type": ctype}
    item = None
    if ctype == "reply":
        item = InboxItem.query.filter_by(
            id=context.get("inbox_item_id"), user_id=user.id).first()
        if item is None:
            return jsonify({
                "error": "That reply target is not in your inbox."}), 400
        ctx["author_name"] = (item.author_display_name
                              or (("@" + item.author_handle)
                                  if item.author_handle else "friend"))
        ctx["author_handle"] = item.author_handle
        ctx["topic"] = (item.topics or [None])[0]
        ctx["heated"] = _looks_heated(item.body)
    elif ctype == "topic":
        topic = (context.get("topic") or "").strip()
        if not topic:
            return jsonify({"error": "Give Jax a topic to draft on."}), 400
        ctx["topic"] = topic
    else:
        seed = (context.get("prompt") or "").strip()
        if not seed:
            return jsonify({
                "error": "Give Jax your own words to start from."}), 400
        ctx["seed"] = seed

    profile, hints, preset, humor_style = _persona_context(user)
    formed = profile is not None
    limit = (min(providers_mod.char_limit(p) for p in platforms)
             if platforms else None)
    suggestions = _generate_suggestions(
        ctx, formed, hints, preset, humor_style, limit)

    draft_platforms = list(platforms) or ([item.platform] if item else [])
    draft = Post(
        user_id=user.id, body=suggestions[0]["body"], source="composer",
        status="draft", target_platforms=draft_platforms,
        reply_to_inbox_item_id=item.id if item else None)
    db.session.add(draft)
    db.session.flush()
    rows = []
    for entry in suggestions:
        row = DraftSuggestion(
            user_id=user.id, post_id=draft.id,
            kind="comment" if ctype == "reply" else "post",
            body=entry["body"], rationale=entry["rationale"],
            status="proposed")
        db.session.add(row)
        rows.append(row)
    db.session.commit()

    return jsonify({
        "draft": _draft_json(user, draft),
        "suggestions": [_suggestion_json(r) for r in rows],
        "persona": {
            "formed": formed,
            "stance": profile.stance if profile else None,
            "profile_version": profile.version if profile else None,
            "preset": preset.slug if preset else None,
            "humor_style": humor_style if formed else None,
            "note": None if formed else NO_PERSONA_NOTE,
        },
    }), 201


@composer_bp.route("/composer/suggestions/<int:suggestion_id>/pick",
                   methods=["POST"])
def pick_suggestion(suggestion_id):
    user, err = _require_user()
    if err:
        return err
    row = DraftSuggestion.query.filter_by(
        id=suggestion_id, user_id=user.id).first()
    if row is None or row.post_id is None:
        return jsonify({"error": "That suggestion is not yours."}), 404
    draft = _get_draft(user, row.post_id)
    if draft is None:
        return jsonify({"error": "That suggestion's draft is gone."}), 404
    if draft.status != "draft":
        return jsonify({
            "error": f"That draft is {draft.status} — its text is "
                     "settled. Start a new draft to use this "
                     "suggestion."}), 409
    draft.body = row.body
    row.status = "approved"
    db.session.commit()
    return jsonify({"draft": _draft_json(user, draft),
                    "suggestion": _suggestion_json(row)})


@composer_bp.route("/composer/suggestions/<int:suggestion_id>/reject",
                   methods=["POST"])
def reject_suggestion(suggestion_id):
    user, err = _require_user()
    if err:
        return err
    row = DraftSuggestion.query.filter_by(
        id=suggestion_id, user_id=user.id).first()
    if row is None:
        return jsonify({"error": "That suggestion is not yours."}), 404
    if row.status == "proposed":
        row.status = "rejected"
        db.session.commit()
    return jsonify({"suggestion": _suggestion_json(row)})
