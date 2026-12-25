"""Sync providers (Batch 3) — one interface, real + fake implementations.

A provider pulls a connected account's OWN content and the interactions
aimed at it, and returns normalized item dicts:

    {
        "platform_item_id": str,
        "kind": "own_post" | "mention" | "reply",
        "author_platform_id": str | None,
        "author_handle": str | None,
        "author_display_name": str | None,
        "body": str,
        "occurred_at": datetime (tz-aware),
        "in_reply_to_id": str | None,
        "engagement": {"likes": int, "replies": int, "reposts": int},
        "group": str | None,
    }

FakeProvider is a TEST/DEV FIXTURE: its items are deterministic, clearly
labelled demo data (the sync engine stamps demo=True on every row it
produces). It is only reachable when the app enables it (tests, or
HOPPA_ENABLE_FAKE=1) and its output is never presented as real user
data. TwitterProvider talks to the real X API with the account's stored
token; it is exercised in tests with the HTTP layer mocked.
"""
import hashlib
import os
from datetime import datetime, timedelta, timezone

import requests

TWITTER_API = "https://api.twitter.com/2"

# Per-platform post length caps the composer validates against
# (Batch 4). A draft aimed at several apps is held to the strictest
# cap among its targets, so what the user approves is what can send.
CHAR_LIMITS = {
    "twitter": 280,
    "bluesky": 300,
    "mastodon": 500,
    "fake": 280,
}
DEFAULT_CHAR_LIMIT = 280


def char_limit(platform):
    return CHAR_LIMITS.get(platform, DEFAULT_CHAR_LIMIT)


def _engagement(metrics):
    metrics = metrics or {}
    return {
        "likes": int(metrics.get("like_count", 0)),
        "replies": int(metrics.get("reply_count", 0)),
        "reposts": int(metrics.get("retweet_count", 0)),
    }


def _parse_ts(raw):
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


class TwitterProvider:
    """Real X API provider. Uses the connected account's decrypted
    access token (decryption happens in SocialAccount's property; the
    token never leaves this call)."""

    platform = "twitter"
    demo = False

    def _get(self, account, path, params):
        resp = requests.get(
            f"{TWITTER_API}{path}",
            headers={"Authorization": f"Bearer {account.access_token}"},
            params=params,
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def _tweet_item(self, tweet, kind, users_by_id):
        author = users_by_id.get(tweet.get("author_id"), {})
        item = {
            "platform_item_id": tweet["id"],
            "kind": kind,
            "author_platform_id": tweet.get("author_id"),
            "author_handle": author.get("username"),
            "author_display_name": author.get("name"),
            "body": tweet.get("text", ""),
            "occurred_at": _parse_ts(tweet.get("created_at")),
            "in_reply_to_id": None,
            "engagement": _engagement(tweet.get("public_metrics")),
            "group": None,
        }
        for ref in tweet.get("referenced_tweets") or []:
            if ref.get("type") == "replied_to":
                item["in_reply_to_id"] = ref.get("id")
        return item

    def _fetch(self, account, path, kind_for):
        data = self._get(account, path, {
            "tweet.fields": "created_at,public_metrics,referenced_tweets,author_id",
            "expansions": "author_id",
            "max_results": 50,
        })
        users_by_id = {
            u["id"]: u for u in (data.get("includes") or {}).get("users", [])
        }
        return [
            self._tweet_item(tweet, kind_for(tweet), users_by_id)
            for tweet in data.get("data") or []
        ]

    def fetch_own_posts(self, account):
        return self._fetch(
            account, f"/users/{account.platform_user_id}/tweets",
            lambda tweet: "own_post")

    def fetch_mentions(self, account):
        return self._fetch(
            account, f"/users/{account.platform_user_id}/mentions",
            lambda tweet: "reply" if any(
                ref.get("type") == "replied_to"
                for ref in tweet.get("referenced_tweets") or []) else "mention")

    def fetch_replies(self, account):
        # X folds replies into the mentions timeline; the sync engine
        # already receives them via fetch_mentions with kind="reply".
        return []

    def post(self, account, body, in_reply_to_id=None):
        """Send one post through the real X API (Batch 4). Raises
        RuntimeError carrying the API's own status and words on
        failure — the composer records it verbatim, never silently."""
        payload = {"text": body}
        if in_reply_to_id:
            payload["reply"] = {"in_reply_to_tweet_id": str(in_reply_to_id)}
        resp = requests.post(
            f"{TWITTER_API}/tweets",
            headers={"Authorization": f"Bearer {account.access_token}",
                     "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"X API error {resp.status_code}: {(resp.text or '')[:300]}")
        data = resp.json() or {}
        return {"platform_post_id": (data.get("data") or {}).get("id"),
                "demo": False}


class FakeProvider:
    """Deterministic demo fixture. Every item is stamped demo by the
    sync engine. The cast is fixed so tests can assert on it:

    - Fred (@frequentfred) interacts often (4 signals — not rare).
    - Ruth (@rare_ruth) interacts exactly once (the rare voice).
    - The user's own posts carry engagement and hashtags, one of which
      (#gardening) matches a common interest pick.
    """

    platform = "fake"
    demo = True

    BASE = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)

    def fetch_own_posts(self, account):
        b = self.BASE
        return [
            {"platform_item_id": "fake-post-1", "kind": "own_post",
             "author_platform_id": "fake-me", "author_handle": "me",
             "author_display_name": "Me",
             "body": "Tomatoes are finally in. #gardening #iowa",
             "occurred_at": b, "in_reply_to_id": None,
             "engagement": {"likes": 40, "replies": 6, "reposts": 3},
             "group": None},
            {"platform_item_id": "fake-post-2", "kind": "own_post",
             "author_platform_id": "fake-me", "author_handle": "me",
             "author_display_name": "Me",
             "body": "Studio day, new loop taking shape. #music",
             "occurred_at": b + timedelta(days=1), "in_reply_to_id": None,
             "engagement": {"likes": 12, "replies": 1, "reposts": 0},
             "group": None},
        ]

    def fetch_mentions(self, account):
        b = self.BASE
        fred = {"author_platform_id": "fake-fred",
                "author_handle": "frequentfred",
                "author_display_name": "Fred"}
        items = []
        for i in range(4):
            items.append({
                "platform_item_id": f"fake-mention-fred-{i + 1}",
                "kind": "reply",
                **fred,
                "body": f"Those tomatoes look great, nice work. ({i + 1})",
                "occurred_at": b + timedelta(hours=2 + i),
                "in_reply_to_id": "fake-post-1",
                "engagement": {"likes": 2, "replies": 0, "reposts": 0},
                "group": "Garden Club" if i == 0 else None,
            })
        items.append({
            "platform_item_id": "fake-mention-ruth-1", "kind": "mention",
            "author_platform_id": "fake-ruth", "author_handle": "rare_ruth",
            "author_display_name": "Ruth",
            "body": "@me your garden post made my week.",
            "occurred_at": b + timedelta(hours=5),
            "in_reply_to_id": None,
            "engagement": {"likes": 1, "replies": 0, "reposts": 0},
            "group": None,
        })
        return items

    def fetch_replies(self, account):
        return []

    def post(self, account, body, in_reply_to_id=None):
        """Deterministic demo send: the returned id is a hash of the
        send, stamped demo like everything this fixture produces."""
        digest = hashlib.sha256(
            f"{account.id}:{in_reply_to_id}:{body}".encode("utf-8")
        ).hexdigest()[:16]
        return {"platform_post_id": f"fake-sent-{digest}", "demo": True}


# ---------------------------------------------------------------------------
# Registry + configuration
# ---------------------------------------------------------------------------

PROVIDERS = {
    "twitter": TwitterProvider,
    "fake": FakeProvider,
}

# Surfaces the connections screen lists. Capabilities for these live in
# platform_capabilities (seeded in capabilities_seed.py); a surface with
# no provider yet can be listed honestly but cannot connect.
SURFACES = (
    {"platform": "twitter", "label": "X (Twitter)"},
    {"platform": "bluesky", "label": "Bluesky"},
    {"platform": "mastodon", "label": "Mastodon"},
)


def fake_enabled(app_config=None):
    if app_config is not None and app_config.get("TESTING"):
        return True
    return os.environ.get("HOPPA_ENABLE_FAKE") == "1"


def platform_configured(platform):
    """Env-only configuration check. Secrets are never hard-coded and
    never returned — this answers only 'is it set up?'."""
    if platform == "twitter":
        return bool(os.environ.get("TWITTER_CLIENT_ID")
                    and os.environ.get("TWITTER_REDIRECT_URI"))
    if platform == "fake":
        return True
    return False


def get_provider(platform, app_config=None):
    if platform == "fake" and not fake_enabled(app_config):
        return None
    cls = PROVIDERS.get(platform)
    return cls() if cls else None
