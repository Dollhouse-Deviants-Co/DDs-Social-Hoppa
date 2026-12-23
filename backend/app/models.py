"""SQLAlchemy schema for DD's - Social Hoppa'.

Design rules (BUILD-PLAN.md §3):
- Persona data (quiz answers, profiles, scores) is structurally separate from
  account content (posts) — restarting a persona never touches a user's posts.
- OAuth tokens are encrypted at rest: SocialAccount only stores ciphertext in
  the *_encrypted columns; the access_token / refresh_token properties
  encrypt/decrypt transparently.
- quiz_answers is append-only: answers are never retaken or overwritten; a
  new stance run is new rows.
- Confidence on dimension_scores is a stored value, not computed on the fly.
"""
from datetime import datetime, timezone

from . import crypto
from .extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=True)

    # Age gate (16+ floor; 16–17 = teen tier). See app/age_gate.py.
    date_of_birth = db.Column(db.Date, nullable=False)
    teen_tier = db.Column(db.Boolean, nullable=False, default=False)

    # Consent records.
    terms_accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    data_processing_consented_at = db.Column(db.DateTime(timezone=True), nullable=True)

    # i18n: language is data, not code. Locale is stored per user from day one.
    locale = db.Column(db.String(10), nullable=False, default="en")
    timezone_name = db.Column(db.String(64), nullable=True)

    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    social_accounts = db.relationship(
        "SocialAccount", backref="user", lazy=True, cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<User {self.email}>"


class SocialAccount(db.Model):
    """A connected social platform account. Tokens are stored ENCRYPTED only."""

    __tablename__ = "social_accounts"
    __table_args__ = (
        db.UniqueConstraint("user_id", "platform", "platform_user_id",
                            name="uq_social_account_user_platform"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    platform_user_id = db.Column(db.String(255), nullable=True)

    # Ciphertext only — never write plaintext tokens to these columns directly.
    access_token_encrypted = db.Column(db.Text, nullable=True)
    refresh_token_encrypted = db.Column(db.Text, nullable=True)

    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    scopes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(32), nullable=False, default="connected")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    @property
    def access_token(self):
        return crypto.decrypt_token(self.access_token_encrypted)

    @access_token.setter
    def access_token(self, value):
        self.access_token_encrypted = crypto.encrypt_token(value)

    @property
    def refresh_token(self):
        return crypto.decrypt_token(self.refresh_token_encrypted)

    @refresh_token.setter
    def refresh_token(self, value):
        self.refresh_token_encrypted = crypto.encrypt_token(value)

    def __repr__(self):
        return f"<SocialAccount {self.platform} for User {self.user_id}>"


# ---------------------------------------------------------------------------
# Persona system (structurally separate from account content)
# ---------------------------------------------------------------------------

class QuizItem(db.Model):
    __tablename__ = "quiz_items"

    id = db.Column(db.Integer, primary_key=True)
    # Item wording lives in i18n locale data keyed by text_key; text is the
    # English source string kept for authoring/reference.
    text_key = db.Column(db.String(120), unique=True, nullable=False)
    text = db.Column(db.Text, nullable=False)
    dimension = db.Column(db.String(50), nullable=False, index=True)
    facet = db.Column(db.String(50), nullable=True)
    information_rank = db.Column(db.Float, nullable=False, default=0.0)
    # likert | scenario | admission | forced_choice | preference
    style = db.Column(db.String(32), nullable=False, default="likert")
    # IPIP item id, or "original" for items written for Jax.
    source = db.Column(db.String(120), nullable=False, default="original")
    active = db.Column(db.Boolean, nullable=False, default=True)
    # Batch 1 additions: scoring key (+1 = agreement raises the dimension,
    # -1 = agreement lowers it; reverse-keyed items score as 6 - response),
    # the deliberate phrasing mix (plain | situated), and the consistency-pair
    # tag — two items sharing a pair_group are near-duplicates with opposite
    # keying, seeded far apart; disagreement lowers confidence, never accuses.
    keyed_direction = db.Column(db.Integer, nullable=False, default=1)
    phrasing = db.Column(db.String(16), nullable=False, default="plain")
    pair_group = db.Column(db.String(40), nullable=True, index=True)


class QuizAnswer(db.Model):
    """Append-only. Never update or delete rows here; a new run is new rows."""

    __tablename__ = "quiz_answers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("quiz_items.id"), nullable=False)
    # actual | past | ideal | ought (stance the run was taken under)
    stance = db.Column(db.String(32), nullable=False)
    response = db.Column(db.Text, nullable=False)
    answered_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class PersonaProfile(db.Model):
    __tablename__ = "persona_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    stance = db.Column(db.String(32), nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    is_active_presentation = db.Column(db.Boolean, nullable=False, default=False)
    archived = db.Column(db.Boolean, nullable=False, default=False)
    # Batch 1: PLAN.md §3.2 dimension→behavior mapping, stored as data on
    # every version (voice / comment-style / heat-weighting / presentation
    # hints per dimension). Batch 2 renders it; Batch 1 writes it.
    behavior_hints = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    scores = db.relationship(
        "DimensionScore", backref="profile", lazy=True, cascade="all, delete-orphan"
    )


class DimensionScore(db.Model):
    __tablename__ = "dimension_scores"
    __table_args__ = (
        db.UniqueConstraint("profile_id", "dimension", name="uq_score_profile_dimension"),
    )

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("persona_profiles.id"), nullable=False)
    dimension = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Float, nullable=False)
    # Stored confidence (0.0–1.0) — the honest replacement for a progress bar.
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Preset(db.Model):
    """A persona preset recipe (PLAN.md §4): dimension settings + presentation
    + voice pack + sample lines + do/don't rules, all stored as JSON data."""

    __tablename__ = "presets"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    dimension_settings = db.Column(db.JSON, nullable=False, default=dict)
    presentation = db.Column(db.JSON, nullable=False, default=dict)
    voice_pack = db.Column(db.JSON, nullable=False, default=dict)
    sample_lines = db.Column(db.JSON, nullable=False, default=list)
    rules = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Interest(db.Model):
    __tablename__ = "interests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(32), nullable=False)  # topic | format | platform
    value = db.Column(db.String(255), nullable=False)
    weight = db.Column(db.Float, nullable=False, default=1.0)


# ---------------------------------------------------------------------------
# Account content (owned by the account, never by a persona version)
# ---------------------------------------------------------------------------

class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False, default="")
    media = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class ScheduledPost(db.Model):
    __tablename__ = "scheduled_posts"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    scheduled_for = db.Column(db.DateTime(timezone=True), nullable=False)
    status = db.Column(db.String(32), nullable=False, default="scheduled")


class PlatformPost(db.Model):
    __tablename__ = "platform_posts"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    social_account_id = db.Column(db.Integer, db.ForeignKey("social_accounts.id"), nullable=False)
    platform_post_id = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="pending")
    error = db.Column(db.Text, nullable=True)
    sent_at = db.Column(db.DateTime(timezone=True), nullable=True)


class DraftSuggestion(db.Model):
    """Jax proposes; the user disposes. Nothing sends without approval."""

    __tablename__ = "draft_suggestions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(32), nullable=False, default="comment")  # comment | post
    body = db.Column(db.Text, nullable=False)
    rationale = db.Column(db.JSON, nullable=False, default=dict)
    status = db.Column(db.String(32), nullable=False, default="proposed")  # proposed|approved|rejected|sent
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


# ---------------------------------------------------------------------------
# Organic interaction signals + platform capability record
# ---------------------------------------------------------------------------

class InteractionSignal(db.Model):
    """One row per reply/mention on the user's own connected accounts.

    Weighting inputs are stored exactly as the platform granted them; where a
    platform grants no tenure, hoppa_first_seen_at is Hoppa's own observed
    proxy and must be labelled as such (never as platform friendship tenure).
    Collection starts in Batch 3; the schema lands in Batch 0 because tenure
    history cannot be backfilled.
    """

    __tablename__ = "interaction_signals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    social_account_id = db.Column(db.Integer, db.ForeignKey("social_accounts.id"), nullable=True)
    platform = db.Column(db.String(50), nullable=False)
    platform_event_id = db.Column(db.String(255), nullable=True)
    actor_platform_id = db.Column(db.String(255), nullable=True)
    actor_display_name = db.Column(db.String(255), nullable=True)
    signal_type = db.Column(db.String(32), nullable=False, default="reply")  # reply | mention
    content_excerpt = db.Column(db.Text, nullable=True)

    # Weighting inputs (nullable: store only what the platform actually grants)
    relationship_class = db.Column(db.String(32), nullable=False, default="unknown")  # friend | random | unknown
    platform_tenure_days = db.Column(db.Integer, nullable=True)  # platform-granted only
    hoppa_first_seen_at = db.Column(db.DateTime(timezone=True), nullable=True)  # Hoppa-observed proxy
    mutuals_count = db.Column(db.Integer, nullable=True)
    shared_groups = db.Column(db.JSON, nullable=False, default=list)
    shared_interests = db.Column(db.JSON, nullable=False, default=list)
    actor_location = db.Column(db.String(255), nullable=True)
    weight = db.Column(db.Float, nullable=True)

    occurred_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class PlatformCapability(db.Model):
    """Per-platform record of what the platform actually grants a third-party
    app. The UI and listing copy may only promise capabilities this table
    marks as granted. Almost no platform grants the user's algorithmic home
    feed — grants_home_feed defaults to False and stays that way unless a
    platform's own docs say otherwise.
    """

    __tablename__ = "platform_capabilities"

    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(50), unique=True, nullable=False)
    tier = db.Column(db.Integer, nullable=True)  # 1 open | 2 gated | 3 limited | 4 closed

    can_read_own_content = db.Column(db.Boolean, nullable=False, default=False)
    can_read_replies = db.Column(db.Boolean, nullable=False, default=False)
    can_read_mentions = db.Column(db.Boolean, nullable=False, default=False)
    can_read_insights = db.Column(db.Boolean, nullable=False, default=False)
    can_read_trends = db.Column(db.Boolean, nullable=False, default=False)
    can_post = db.Column(db.Boolean, nullable=False, default=False)
    can_schedule = db.Column(db.Boolean, nullable=False, default=False)
    grants_home_feed = db.Column(db.Boolean, nullable=False, default=False)

    # Relationship metadata (the interaction-signal weights)
    rel_friend_list = db.Column(db.Boolean, nullable=False, default=False)
    rel_tenure = db.Column(db.Boolean, nullable=False, default=False)
    rel_mutuals = db.Column(db.Boolean, nullable=False, default=False)
    rel_location = db.Column(db.Boolean, nullable=False, default=False)

    notes = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


# ---------------------------------------------------------------------------
# Payments (Batch 1.75 base layer — provider-abstracted, entitlement-first)
#
# SECURITY RULE: payment instruments never touch this schema. There are NO
# card / PAN / CVV / expiry columns anywhere — checkout is provider-hosted
# and we store only provider-issued identifiers (customer id, subscription
# id), subscription status, and entitlement flags. tests/test_payments.py
# carries a schema guard that fails if a card-shaped column ever appears.
# ---------------------------------------------------------------------------

class PaymentCustomer(db.Model):
    """Links a user to their customer record at a payment provider."""

    __tablename__ = "payment_customers"
    __table_args__ = (
        db.UniqueConstraint("user_id", "provider", name="uq_payment_customer_user_provider"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    provider = db.Column(db.String(32), nullable=False)  # stripe | fake
    provider_customer_id = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Subscription(db.Model):
    """A provider subscription, mirrored locally for status reads.

    The provider is the source of truth; webhooks keep this row current.
    Pricing and tiers are NOT modeled here — a subscription grants whatever
    feature keys its webhook events carry.
    """

    __tablename__ = "subscriptions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    provider = db.Column(db.String(32), nullable=False)
    provider_subscription_id = db.Column(db.String(255), unique=True, nullable=False)
    status = db.Column(db.String(32), nullable=False, default="incomplete")
    current_period_end = db.Column(db.DateTime(timezone=True), nullable=True)
    cancel_at_period_end = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Entitlement(db.Model):
    """Current-state entitlement: does this user hold this feature key?

    One row per (user, feature_key); `granted` flips as subscriptions start
    and stop. The app checks entitlements — never the provider directly —
    so providers and pricing can change without touching feature code.
    """

    __tablename__ = "entitlements"
    __table_args__ = (
        db.UniqueConstraint("user_id", "feature_key", name="uq_entitlement_user_feature"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    feature_key = db.Column(db.String(120), nullable=False)
    granted = db.Column(db.Boolean, nullable=False, default=False)
    # Where the current state came from, e.g. "stripe_webhook",
    # "fake_webhook", "manual". Never a payment instrument reference.
    source = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class PaymentWebhookEvent(db.Model):
    """One row per processed provider webhook event — the idempotency ledger.

    A replayed event (same provider + provider_event_id) is acknowledged
    but never applied twice.
    """

    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        db.UniqueConstraint("provider", "provider_event_id",
                            name="uq_webhook_event_provider_event"),
    )

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(32), nullable=False)
    provider_event_id = db.Column(db.String(255), nullable=False)
    event_type = db.Column(db.String(120), nullable=False)
    processed_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


# ---------------------------------------------------------------------------
# Accessibility settings (Batch 1.75 base layer — Sensory Suite as data)
# ---------------------------------------------------------------------------

class AccessibilitySettings(db.Model):
    """Per-user Sensory Suite settings, persisted (AGENTS.md SOPs).

    One row per user; a missing row means SOP defaults (see
    app/accessibility.py DEFAULTS). The frontend mirrors these keys 1:1.
    """

    __tablename__ = "accessibility_settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False, index=True)
    # standard | deuteranomaly | protanomaly | deuteranopia | protanopia |
    # tritanomaly | tritanopia | achromatopsia
    palette = db.Column(db.String(32), nullable=False, default="standard")
    tooltips_enabled = db.Column(db.Boolean, nullable=False, default=True)
    tooltip_delay_ms = db.Column(db.Integer, nullable=False, default=500)
    scrollbar_enabled = db.Column(db.Boolean, nullable=False, default=True)
    scrollbar_width = db.Column(db.Integer, nullable=False, default=50)  # px, 24–64
    safe_motion = db.Column(db.Boolean, nullable=False, default=False)
    text_scale = db.Column(db.Float, nullable=False, default=1.0)
    high_contrast = db.Column(db.Boolean, nullable=False, default=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
