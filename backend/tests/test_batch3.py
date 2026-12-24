"""Batch 3 — Aggregator core: connections, sync, inbox, real heat, layout.

Dynamic-first: real HTTP flow through the Flask test client. The X
token exchange and X API reads are mocked at the requests layer (no
live platform calls in tests, no real credentials anywhere); the
FakeProvider drives the full sync lifecycle. Hard rules covered:
honest 503 when a platform is not configured, tokens stored encrypted
only, signals recorded from the first sync, heat computed from synced
data with the rare-voice flag, layout plate validation, and
cross-user isolation throughout.
"""
import pytest
from urllib.parse import parse_qs, urlparse

from app.extensions import db
from app.models import (
    InboxItem,
    InteractionSignal,
    PlatformPost,
    Post,
    SocialAccount,
)


def register(client, adult_dob, email="batch3@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def connect_fake(client):
    resp = client.get("/connections/fake/connect")
    assert resp.status_code == 200, resp.get_json()
    return resp


def sync_fake(client):
    resp = client.post("/connections/fake/sync")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["synced"]


# ------------------------------------------------------------ connections

def test_connections_require_auth(client):
    assert client.get("/connections").status_code == 401
    assert client.get("/inbox").status_code == 401
    assert client.get("/layout/phone-1").status_code == 401


def test_connections_list_surfaces_and_honest_configuration(client, adult_dob, monkeypatch):
    monkeypatch.delenv("TWITTER_CLIENT_ID", raising=False)
    monkeypatch.delenv("TWITTER_REDIRECT_URI", raising=False)
    register(client, adult_dob)
    surfaces = {s["platform"]: s for s in client.get("/connections").get_json()["connections"]}
    twitter = surfaces["twitter"]
    assert twitter["configured"] is False
    assert twitter["account"] is None
    # The capability ledger rides along — and never promises a home feed.
    assert twitter["capabilities"]["can_read_mentions"] is True
    assert twitter["capabilities"]["grants_home_feed"] is False
    # Listed-but-not-landed surfaces say so.
    assert surfaces["bluesky"]["connectable"] is False
    # The demo fixture is available in tests and labelled as demo.
    assert surfaces["fake"]["label"].lower().startswith("demo")


def test_connect_unconfigured_platform_is_honest_503(client, adult_dob, monkeypatch):
    monkeypatch.delenv("TWITTER_CLIENT_ID", raising=False)
    monkeypatch.delenv("TWITTER_REDIRECT_URI", raising=False)
    register(client, adult_dob)
    resp = client.get("/connections/twitter/connect")
    assert resp.status_code == 503
    assert "not configured yet" in resp.get_json()["error"]
    resp = client.get("/connections/bluesky/connect")
    assert resp.status_code == 503


def test_twitter_connect_configured_redirects_to_pkce_flow(client, adult_dob, monkeypatch):
    monkeypatch.setenv("TWITTER_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("TWITTER_REDIRECT_URI", "http://localhost/connections/twitter/callback")
    register(client, adult_dob)
    resp = client.get("/connections/twitter/connect")
    assert resp.status_code == 302
    assert "/auth/twitter/login" in resp.headers["Location"]
    resp = client.get("/connections/twitter/login".replace("/connections", "/auth"))
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("https://twitter.com/i/oauth2/authorize")


# ------------------------------------------------------- X OAuth callback

class _Resp:
    def __init__(self, payload, ok=True, text=""):
        self._payload, self.ok, self.text = payload, ok, text

    def json(self):
        return self._payload


def test_twitter_callback_stores_tokens_encrypted(client, adult_dob, app, monkeypatch):
    monkeypatch.setenv("TWITTER_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("TWITTER_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("TWITTER_REDIRECT_URI", "http://localhost/connections/twitter/callback")
    register(client, adult_dob)

    login = client.get("/auth/twitter/login")
    state = parse_qs(urlparse(login.headers["Location"]).query)["state"][0]

    import app.platforms.twitter as twitter_mod

    def fake_post(url, data=None, headers=None):
        assert url == twitter_mod.TOKEN_URL
        return _Resp({"access_token": "plain-access-token",
                      "refresh_token": "plain-refresh-token",
                      "scope": twitter_mod.SCOPES, "expires_in": 7200})

    def fake_get(url, headers=None):
        assert headers["Authorization"] == "Bearer plain-access-token"
        return _Resp({"data": {"id": "tw-42", "username": "someone"}})

    monkeypatch.setattr(twitter_mod.requests, "post", fake_post)
    monkeypatch.setattr(twitter_mod.requests, "get", fake_get)

    resp = client.get("/connections/twitter/callback",
                      query_string={"state": state, "code": "auth-code"})
    # The connections callback delegates to the platform module's flow.
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/auth/twitter/callback")
    resp = client.get(resp.headers["Location"])
    assert resp.status_code == 200, resp.get_json()
    with app.app_context():
        account = SocialAccount.query.filter_by(platform="twitter").one()
        assert account.platform_user_id == "tw-42"
        assert account.status == "connected"
        # Ciphertext at rest; plaintext only through the property.
        assert account.access_token_encrypted != "plain-access-token"
        assert "plain-access-token" not in account.access_token_encrypted
        assert account.access_token == "plain-access-token"
        assert account.refresh_token == "plain-refresh-token"


# ------------------------------------------------------------- fake lifecycle

def test_fake_connect_sync_inbox_and_signals(client, adult_dob, app):
    user_id = register(client, adult_dob)
    connect_fake(client)
    with app.app_context():
        account = SocialAccount.query.filter_by(platform="fake").one()
        assert account.access_token_encrypted != "fake-access-token"
        assert account.access_token == "fake-access-token"

    counts = sync_fake(client)
    assert counts == {"own_posts": 2, "mentions": 1, "replies": 4, "signals": 5}

    inbox = client.get("/inbox").get_json()
    assert inbox["connected_platforms"] == 1
    assert len(inbox["items"]) == 7
    # Merged and time-ordered, newest first.
    times = [i["occurred_at"] for i in inbox["items"]]
    assert times == sorted(times, reverse=True)
    assert all(i["demo"] is True for i in inbox["items"])
    # Platform + kind filters.
    assert len(client.get("/inbox?platform=fake").get_json()["items"]) == 7
    assert len(client.get("/inbox?platform=twitter").get_json()["items"]) == 0
    assert len(client.get("/inbox?kind=reply").get_json()["items"]) == 4
    assert len(client.get("/inbox?kind=mention,reply").get_json()["items"]) == 5

    with app.app_context():
        # Own posts mirrored into the account-content home.
        assert Post.query.filter_by(user_id=user_id).count() == 2
        assert PlatformPost.query.count() == 2
        signals = InteractionSignal.query.filter_by(user_id=user_id).all()
        assert len(signals) == 5
        by_actor = {}
        for s in signals:
            by_actor[s.actor_handle] = by_actor.get(s.actor_handle, 0) + 1
            assert s.hoppa_first_seen_at is not None
            assert s.relationship_class == "unknown"  # nothing inferred
        assert by_actor == {"frequentfred": 4, "rare_ruth": 1}

    # Re-sync is an upsert, not a duplication.
    counts = sync_fake(client)
    assert counts["signals"] == 0
    assert len(client.get("/inbox").get_json()["items"]) == 7
    with app.app_context():
        assert InteractionSignal.query.filter_by(user_id=user_id).count() == 5
        assert InboxItem.query.filter_by(user_id=user_id).count() == 7


def test_disconnect_revokes_local_tokens(client, adult_dob, app):
    register(client, adult_dob)
    connect_fake(client)
    resp = client.delete("/connections/fake")
    assert resp.status_code == 200
    with app.app_context():
        assert SocialAccount.query.filter_by(platform="fake").count() == 0
    assert client.delete("/connections/fake").status_code == 404
    assert client.post("/connections/fake/sync").status_code == 409


def test_sync_requires_connection(client, adult_dob):
    register(client, adult_dob)
    assert client.post("/connections/twitter/sync").status_code == 409


# ------------------------------------------------------------- twitter sync

class _ApiResp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_twitter_sync_with_mocked_api(client, adult_dob, app, monkeypatch):
    user_id = register(client, adult_dob)
    with app.app_context():
        account = SocialAccount(
            user_id=user_id, platform="twitter", platform_user_id="tw-42",
            status="connected")
        account.access_token = "plain-access-token"
        db.session.add(account)
        db.session.commit()

    tweets = {"data": [{
        "id": "t1", "text": "Shipping day #buildinpublic",
        "author_id": "tw-42", "created_at": "2026-12-20T10:00:00.000Z",
        "public_metrics": {"like_count": 9, "reply_count": 2, "retweet_count": 1},
    }], "includes": {"users": [{"id": "tw-42", "username": "someone", "name": "Some One"}]}}
    mentions = {"data": [{
        "id": "m1", "text": "@someone congrats!", "author_id": "tw-7",
        "created_at": "2026-12-20T11:00:00.000Z",
        "public_metrics": {"like_count": 1, "reply_count": 0, "retweet_count": 0},
        "referenced_tweets": [{"type": "replied_to", "id": "t1"}],
    }], "includes": {"users": [{"id": "tw-7", "username": "pal", "name": "Pal"}]}}

    import app.platforms.providers as providers_mod

    def fake_get(url, headers=None, params=None, timeout=None):
        assert headers["Authorization"] == "Bearer plain-access-token"
        return _ApiResp(mentions if url.endswith("/mentions") else tweets)

    monkeypatch.setattr(providers_mod.requests, "get", fake_get)
    resp = client.post("/connections/twitter/sync")
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["synced"] == {
        "own_posts": 1, "mentions": 0, "replies": 1, "signals": 1}
    items = client.get("/inbox").get_json()["items"]
    assert {i["platform_item_id"] for i in items} == {"t1", "m1"}
    assert all(i["demo"] is False for i in items)


# ------------------------------------------------------------------- heat

def test_heat_placeholder_until_synced(client, adult_dob):
    register(client, adult_dob)
    heat = client.get("/heat").get_json()
    assert heat["placeholder"] is True


def test_heat_real_from_synced_data_with_rare_voice(client, adult_dob):
    register(client, adult_dob)
    client.post("/interests", json={"kind": "topic", "value": "gardening"})
    connect_fake(client)
    sync_fake(client)
    heat = client.get("/heat").get_json()
    assert heat["placeholder"] is False
    lanes = {lane["key"]: lane for lane in heat["lanes"]}
    assert all(lane["status"] == "real" for lane in lanes.values())

    topics = {i["label"]: i for i in lanes["topics"]["items"]}
    assert topics["gardening"]["source"] == "synced+interest"
    assert topics["gardening"]["score"] >= topics["music"]["score"]

    conversations = lanes["conversations"]["items"]
    assert conversations[0]["in_reply_to_id"] == "fake-post-1"
    assert conversations[0]["count"] == 4

    groups = {i["label"] for i in lanes["groups"]["items"]}
    assert groups == {"Garden Club"}

    people = {i["handle"]: i for i in lanes["people"]["items"]}
    assert people["rare_ruth"]["rare_voice"] is True
    assert people["rare_ruth"]["notable"] is True
    assert people["frequentfred"]["rare_voice"] is False
    assert people["frequentfred"]["count"] == 4


# ----------------------------------------------------------------- layout

def test_layout_defaults_put_and_validation(client, adult_dob):
    register(client, adult_dob)
    got = client.get("/layout/phone-1").get_json()
    assert got["layout"]["order"] == [
        "feed", "heat", "waiting", "compose", "posts", "calendar", "jax"]
    assert got["layout"]["hidden"] == []

    resp = client.put("/layout/phone-1", json={
        "order": ["heat", "feed", "jax"], "hidden": ["jax"]})
    assert resp.status_code == 200
    got = client.get("/layout/phone-1").get_json()
    assert got["layout"] == {"order": ["heat", "feed", "jax"], "hidden": ["jax"]}

    bad = client.put("/layout/phone-1", json={
        "order": ["feed", "teleporter"], "hidden": []})
    assert bad.status_code == 400
    assert "teleporter" in bad.get_json()["error"]
    # The bad write did not stick.
    assert client.get("/layout/phone-1").get_json()["layout"]["order"] == [
        "heat", "feed", "jax"]


def test_cross_user_isolation(client, adult_dob, app):
    register(client, adult_dob, email="owner@example.com")
    connect_fake(client)
    sync_fake(client)
    client.put("/layout/shared-key", json={"order": ["heat", "feed"], "hidden": []})
    client.post("/auth/logout")

    register(client, adult_dob, email="other@example.com")
    assert client.get("/inbox").get_json()["items"] == []
    surfaces = {s["platform"]: s for s in client.get("/connections").get_json()["connections"]}
    assert surfaces["fake"]["account"] is None
    # Same device key, different user: their own default, not the owner's.
    got = client.get("/layout/shared-key").get_json()
    assert got["layout"]["order"][0] == "feed"
    assert client.get("/heat").get_json()["placeholder"] is True
