"""Platform capability seed (Batch 3).

The capability table is the honesty ledger: UI and listing copy may
only promise what a row here marks as granted (BUILD-PLAN.md §3). Rows
are inserted when missing and never overwritten, so a hand-corrected
row survives reboots — same discipline as the quiz/preset seeders.
"""
from ..extensions import db
from ..models import PlatformCapability

CAPABILITIES = (
    {
        # X API v2 on a paid tier: own tweets, mentions (replies ride
        # along), posting. No algorithmic home feed, no trends for a
        # user's own account view, no relationship metadata beyond ids.
        "platform": "twitter", "tier": 2,
        "can_read_own_content": True, "can_read_replies": True,
        "can_read_mentions": True, "can_read_insights": False,
        "can_read_trends": False, "can_post": True, "can_schedule": False,
        "grants_home_feed": False,
        "rel_friend_list": False, "rel_tenure": False,
        "rel_mutuals": False, "rel_location": False,
        "notes": "X API v2, paid tier. Mentions timeline carries replies. "
                 "Relationship weights degrade to Hoppa-observed history.",
    },
    {
        "platform": "bluesky", "tier": 1,
        "can_read_own_content": True, "can_read_replies": True,
        "can_read_mentions": True, "can_read_insights": False,
        "can_read_trends": False, "can_post": True, "can_schedule": False,
        "grants_home_feed": False,
        "rel_friend_list": True, "rel_tenure": False,
        "rel_mutuals": False, "rel_location": False,
        "notes": "AT Protocol. Connector lands after X; listed honestly "
                 "as not connectable yet.",
    },
    {
        "platform": "mastodon", "tier": 1,
        "can_read_own_content": True, "can_read_replies": True,
        "can_read_mentions": True, "can_read_insights": False,
        "can_read_trends": True, "can_post": True, "can_schedule": True,
        "grants_home_feed": False,
        "rel_friend_list": True, "rel_tenure": False,
        "rel_mutuals": False, "rel_location": False,
        "notes": "Federated; per-instance. Connector lands after X; "
                 "listed honestly as not connectable yet.",
    },
)


def seed_capabilities() -> int:
    inserted = 0
    existing = {row.platform for row in PlatformCapability.query.all()}
    for spec in CAPABILITIES:
        if spec["platform"] in existing:
            continue
        db.session.add(PlatformCapability(**spec))
        inserted += 1
    if inserted:
        db.session.commit()
    return inserted
