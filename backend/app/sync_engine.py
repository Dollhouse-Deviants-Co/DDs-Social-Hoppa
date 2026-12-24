"""Sync engine (Batch 3).

Pulls one connected account through its provider and lands the result:

- own posts upsert into posts + platform_posts (the account-content
  home from Batch 0) and into inbox_items,
- mentions/replies upsert into inbox_items,
- EVERY mention/reply also records an interaction_signals row —
  append-only observations, deduplicated by platform event id, with
  hoppa_first_seen_at carrying Hoppa's own observed first-seen time
  for that actor (labelled as the proxy it is, never as platform
  friendship tenure).

Collection starts the moment a sync runs: tenure and overlap history
cannot be backfilled later (BUILD-PLAN.md Batch 3). Nothing here
infers a relationship the data does not state — relationship_class
stays "unknown" unless a platform actually grants the classification.
"""
import re

from .extensions import db
from .models import InboxItem, InteractionSignal, PlatformPost, Post, utcnow

_HASHTAG = re.compile(r"#([A-Za-z0-9_]+)")


def extract_topics(body):
    return [m.group(1).lower() for m in _HASHTAG.finditer(body or "")]


def _upsert_inbox_item(user, account, provider, raw):
    row = InboxItem.query.filter_by(
        user_id=user.id, platform=account.platform,
        platform_item_id=raw["platform_item_id"]).first()
    if row is None:
        row = InboxItem(
            user_id=user.id, platform=account.platform,
            platform_item_id=raw["platform_item_id"])
        db.session.add(row)
    row.social_account_id = account.id
    row.kind = raw["kind"]
    row.author_platform_id = raw.get("author_platform_id")
    row.author_handle = raw.get("author_handle")
    row.author_display_name = raw.get("author_display_name")
    row.body = raw.get("body") or ""
    row.in_reply_to_id = raw.get("in_reply_to_id")
    row.topics = extract_topics(row.body)
    row.engagement = raw.get("engagement") or {}
    row.demo = bool(getattr(provider, "demo", False))
    row.occurred_at = raw.get("occurred_at")
    return row


def _mirror_own_post(user, account, raw):
    link = PlatformPost.query.filter_by(
        social_account_id=account.id,
        platform_post_id=raw["platform_item_id"]).first()
    if link is None:
        post = Post(user_id=user.id, body=raw.get("body") or "")
        if raw.get("occurred_at") is not None:
            post.created_at = raw["occurred_at"]
        db.session.add(post)
        db.session.flush()
        link = PlatformPost(
            post_id=post.id, social_account_id=account.id,
            platform_post_id=raw["platform_item_id"], status="synced",
            sent_at=raw.get("occurred_at"))
        db.session.add(link)
    else:
        post = db.session.get(Post, link.post_id)
        if post is not None:
            post.body = raw.get("body") or ""
    return link


def _record_signal(user, account, raw):
    existing = InteractionSignal.query.filter_by(
        user_id=user.id, platform=account.platform,
        platform_event_id=raw["platform_item_id"]).first()
    if existing is not None:
        return False
    actor_id = raw.get("author_platform_id")
    first_seen = None
    if actor_id:
        prior = (InteractionSignal.query
                 .filter_by(user_id=user.id, platform=account.platform,
                            actor_platform_id=actor_id)
                 .order_by(InteractionSignal.hoppa_first_seen_at.asc())
                 .first())
        if prior is not None and prior.hoppa_first_seen_at is not None:
            first_seen = prior.hoppa_first_seen_at
    if first_seen is None:
        first_seen = raw.get("occurred_at") or utcnow()
    db.session.add(InteractionSignal(
        user_id=user.id,
        social_account_id=account.id,
        platform=account.platform,
        platform_event_id=raw["platform_item_id"],
        actor_platform_id=actor_id,
        actor_handle=raw.get("author_handle"),
        actor_display_name=raw.get("author_display_name"),
        signal_type="reply" if raw["kind"] == "reply" else "mention",
        content_excerpt=(raw.get("body") or "")[:280],
        relationship_class="unknown",
        hoppa_first_seen_at=first_seen,
        shared_groups=[raw["group"]] if raw.get("group") else [],
        occurred_at=raw.get("occurred_at"),
    ))
    return True


def sync_account(user, account, provider):
    """Run one sync. Returns counts of what landed."""
    counts = {"own_posts": 0, "mentions": 0, "replies": 0, "signals": 0}
    batches = (
        provider.fetch_own_posts(account),
        provider.fetch_mentions(account),
        provider.fetch_replies(account),
    )
    for batch in batches:
        for raw in batch:
            _upsert_inbox_item(user, account, provider, raw)
            if raw["kind"] == "own_post":
                _mirror_own_post(user, account, raw)
                counts["own_posts"] += 1
            else:
                counts["mentions" if raw["kind"] == "mention" else "replies"] += 1
                if _record_signal(user, account, raw):
                    counts["signals"] += 1
    db.session.commit()
    return counts
