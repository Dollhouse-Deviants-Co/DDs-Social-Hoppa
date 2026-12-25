"""Batch 4 — Composer, scheduling, Jax drafts.

Dynamic-first: real HTTP flow through the Flask test client. The
approval gate is the product's spine and gets exercised from every
side: nothing sends unapproved, nothing schedules unapproved, the
scheduler only sends due + approved drafts, and a multi-app send
reports per-platform truth instead of collapsing it. Jax suggestions
are template composition — the tests measure that the persona's
stored behavior hints measurably change the drafts (cooling-off for a
steady Jax facing a heated reply, names + thanks for a warm Jax,
a spicier variant for a hot Jax) and that a persona-less user gets
honest neutral drafts with the training note attached.
"""
from datetime import datetime, timedelta, timezone

from app.composer import process_due_posts
from app.extensions import db
from app.models import (
    InboxItem,
    PlatformPost,
    Post,
    ScheduledPost,
    SocialAccount,
)


def register(client, adult_dob, email="batch4@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def connect_fake(client):
    resp = client.get("/connections/fake/connect")
    assert resp.status_code == 200, resp.get_json()


def sync_fake(client):
    resp = client.post("/connections/fake/sync")
    assert resp.status_code == 200, resp.get_json()


def apply_preset(client, slug):
    resp = client.post(f"/presets/{slug}/apply", json={})
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def make_draft(client, body="Hello from The Lab.", platforms=("fake",), **kw):
    payload = {"body": body, "platforms": list(platforms)}
    payload.update(kw)
    resp = client.post("/composer/drafts", json=payload)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["draft"]


def future_iso(hours=2):
    return (datetime.now(timezone.utc)
            + timedelta(hours=hours)).isoformat()


def make_inbox_item(app, user_id, body, handle="angryandy", name="Andy"):
    with app.app_context():
        row = InboxItem(
            user_id=user_id, platform="fake",
            platform_item_id="heated-1", kind="reply",
            author_platform_id="fake-andy", author_handle=handle,
            author_display_name=name, body=body,
            occurred_at=datetime.now(timezone.utc))
        db.session.add(row)
        db.session.commit()
        return row.id


HEATED = "This is WRONG and you should be ASHAMED!! Unbelievable, pathetic."


# ------------------------------------------------------------ auth + CRUD

def test_composer_requires_auth(client):
    assert client.get("/composer/drafts").status_code == 401
    assert client.post("/composer/drafts", json={}).status_code == 401
    assert client.get("/composer/calendar").status_code == 401
    assert client.post("/composer/suggest", json={}).status_code == 401
    assert client.post("/composer/drafts/1/approve").status_code == 401
    assert client.post("/composer/drafts/1/send").status_code == 401


def test_draft_crud_and_lab_only_holds_composer_drafts(client, adult_dob):
    register(client, adult_dob)
    connect_fake(client)
    sync_fake(client)  # mirrors synced posts into `posts` — not drafts
    assert client.get("/composer/drafts").get_json()["drafts"] == []

    draft = make_draft(client)
    assert draft["status"] == "draft"
    assert draft["platforms"] == ["fake"]
    assert draft["char_limits"] == {"fake": 280}

    listed = client.get("/composer/drafts").get_json()["drafts"]
    assert [d["id"] for d in listed] == [draft["id"]]

    edited = client.put(f"/composer/drafts/{draft['id']}",
                        json={"body": "Edited in The Lab."})
    assert edited.status_code == 200
    assert edited.get_json()["draft"]["body"] == "Edited in The Lab."

    gone = client.delete(f"/composer/drafts/{draft['id']}")
    assert gone.status_code == 200
    assert client.get("/composer/drafts").get_json()["drafts"] == []
    assert client.get(f"/composer/drafts/{draft['id']}").status_code == 404


def test_create_validation(client, adult_dob):
    register(client, adult_dob)
    empty = client.post("/composer/drafts",
                        json={"body": "  ", "platforms": ["fake"]})
    assert empty.status_code == 400
    no_apps = client.post("/composer/drafts",
                          json={"body": "Hi.", "platforms": []})
    assert no_apps.status_code == 400
    unknown = client.post("/composer/drafts",
                          json={"body": "Hi.", "platforms": ["myspace"]})
    assert unknown.status_code == 400
    # 281 characters fits Mastodon's 500, breaks X's 280.
    long_body = "x" * 281
    too_long = client.post("/composer/drafts", json={
        "body": long_body, "platforms": ["twitter"]})
    assert too_long.status_code == 400
    assert "280" in too_long.get_json()["error"]
    fits = client.post("/composer/drafts", json={
        "body": long_body, "platforms": ["mastodon"]})
    assert fits.status_code == 201
    bad_reply = client.post("/composer/drafts", json={
        "body": "Hi.", "platforms": ["fake"],
        "reply_to_inbox_item_id": 99999})
    assert bad_reply.status_code == 400


def test_edit_only_while_draft(client, adult_dob):
    register(client, adult_dob)
    draft = make_draft(client)
    resp = client.post(f"/composer/drafts/{draft['id']}/approve")
    assert resp.status_code == 200
    edited = client.put(f"/composer/drafts/{draft['id']}",
                        json={"body": "Too late."})
    assert edited.status_code == 409


# ------------------------------------------------------------ the gate

def test_send_requires_approval_then_sends_via_provider(client, adult_dob, app):
    user_id = register(client, adult_dob)
    connect_fake(client)
    draft = make_draft(client)

    blocked = client.post(f"/composer/drafts/{draft['id']}/send")
    assert blocked.status_code == 409

    approved = client.post(f"/composer/drafts/{draft['id']}/approve")
    assert approved.status_code == 200
    body = approved.get_json()["draft"]
    assert body["status"] == "approved" and body["approved_at"]

    sent = client.post(f"/composer/drafts/{draft['id']}/send")
    assert sent.status_code == 200, sent.get_json()
    result = sent.get_json()["send"]
    assert result["ok"] is True and result["partial"] is False
    assert result["results"][0]["platform"] == "fake"
    assert result["results"][0]["demo"] is True
    assert result["results"][0]["platform_post_id"].startswith("fake-sent-")
    assert sent.get_json()["draft"]["status"] == "sent"

    with app.app_context():
        rows = PlatformPost.query.filter_by(post_id=draft["id"]).all()
        assert len(rows) == 1 and rows[0].status == "sent"
        assert rows[0].platform_post_id.startswith("fake-sent-")

    again = client.post(f"/composer/drafts/{draft['id']}/send")
    assert again.status_code == 409
    assert user_id  # silence linter; user id exercised via session


def test_schedule_requires_approval_and_a_future_time(client, adult_dob):
    register(client, adult_dob)
    draft = make_draft(client)

    blocked = client.post(f"/composer/drafts/{draft['id']}/schedule",
                          json={"scheduled_for": future_iso()})
    assert blocked.status_code == 409

    client.post(f"/composer/drafts/{draft['id']}/approve")
    past = client.post(f"/composer/drafts/{draft['id']}/schedule", json={
        "scheduled_for": (datetime.now(timezone.utc)
                          - timedelta(hours=1)).isoformat()})
    assert past.status_code == 400
    garbage = client.post(f"/composer/drafts/{draft['id']}/schedule",
                          json={"scheduled_for": "next Tuesday-ish"})
    assert garbage.status_code == 400

    ok = client.post(f"/composer/drafts/{draft['id']}/schedule",
                     json={"scheduled_for": future_iso()})
    assert ok.status_code == 200
    body = ok.get_json()["draft"]
    assert body["status"] == "scheduled" and body["scheduled_for"]

    back = client.post(f"/composer/drafts/{draft['id']}/unschedule")
    assert back.status_code == 200
    assert back.get_json()["draft"]["status"] == "approved"


def test_processor_sends_only_due_and_approved(client, adult_dob, app):
    register(client, adult_dob)
    connect_fake(client)

    due = make_draft(client, body="Due and approved.")
    client.post(f"/composer/drafts/{due['id']}/approve")
    client.post(f"/composer/drafts/{due['id']}/schedule",
                json={"scheduled_for": future_iso(hours=1)})

    not_due = make_draft(client, body="Approved, but not yet.")
    client.post(f"/composer/drafts/{not_due['id']}/approve")
    client.post(f"/composer/drafts/{not_due['id']}/schedule",
                json={"scheduled_for": future_iso(hours=3)})

    gate = make_draft(client, body="Scheduled, approval record missing.")
    client.post(f"/composer/drafts/{gate['id']}/approve")
    client.post(f"/composer/drafts/{gate['id']}/schedule",
                json={"scheduled_for": future_iso(hours=1)})

    with app.app_context():
        past = datetime.now(timezone.utc) - timedelta(minutes=5)
        for draft_id in (due["id"], gate["id"]):
            row = (ScheduledPost.query.filter_by(post_id=draft_id,
                                                 status="scheduled")
                   .first())
            row.scheduled_for = past
        orphan = db.session.get(Post, gate["id"])
        orphan.approved_at = None  # the gate's record is gone
        db.session.commit()

        results = process_due_posts()

    assert [r["draft_id"] for r in results] == [due["id"]]
    assert results[0]["ok"] is True
    states = {d["id"]: d["status"] for d in
              client.get("/composer/drafts").get_json()["drafts"]}
    assert states[due["id"]] == "sent"
    assert states[not_due["id"]] == "scheduled"
    assert states[gate["id"]] == "scheduled"


def test_partial_failure_is_reported_per_platform(client, adult_dob, app):
    register(client, adult_dob)
    connect_fake(client)  # twitter deliberately NOT connected
    draft = make_draft(client, platforms=("fake", "twitter"))
    client.post(f"/composer/drafts/{draft['id']}/approve")
    sent = client.post(f"/composer/drafts/{draft['id']}/send")
    assert sent.status_code == 200, sent.get_json()
    result = sent.get_json()["send"]
    assert result["ok"] is False and result["partial"] is True
    by_platform = {r["platform"]: r for r in result["results"]}
    assert by_platform["fake"]["ok"] is True
    assert by_platform["twitter"]["ok"] is False
    assert "not connected" in by_platform["twitter"]["error"]
    assert sent.get_json()["draft"]["status"] == "failed"
    with app.app_context():
        rows = PlatformPost.query.filter_by(post_id=draft["id"]).all()
        # A row exists for the attempt through the real (fake) account;
        # the unconnected target has no account to hang a row on.
        assert len(rows) == 1 and rows[0].status == "sent"


def test_twitter_failure_recorded_with_the_providers_words(
        client, adult_dob, app, monkeypatch):
    user_id = register(client, adult_dob)
    with app.app_context():
        account = SocialAccount(
            user_id=user_id, platform="twitter",
            platform_user_id="tw-1", status="connected")
        account.access_token = "test-token"
        db.session.add(account)
        db.session.commit()

    class Resp:
        status_code = 403
        text = "Forbidden: the client is not enrolled."

        def json(self):
            return {}

    monkeypatch.setattr(
        "app.platforms.providers.requests.post", lambda *a, **k: Resp())

    draft = make_draft(client, platforms=("twitter",))
    client.post(f"/composer/drafts/{draft['id']}/approve")
    sent = client.post(f"/composer/drafts/{draft['id']}/send")
    assert sent.status_code == 200, sent.get_json()
    result = sent.get_json()["send"]
    assert result["ok"] is False
    assert "403" in result["results"][0]["error"]
    assert sent.get_json()["draft"]["status"] == "failed"
    with app.app_context():
        row = PlatformPost.query.filter_by(post_id=draft["id"]).one()
        assert row.status == "failed" and "403" in row.error


# ------------------------------------------------------------ calendar

def test_calendar_range(client, adult_dob):
    register(client, adult_dob)
    draft = make_draft(client)
    client.post(f"/composer/drafts/{draft['id']}/approve")
    when = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    client.post(f"/composer/drafts/{draft['id']}/schedule",
                json={"scheduled_for": when})

    now = datetime.now(timezone.utc)
    wide = client.get("/composer/calendar", query_string={
        "from": (now - timedelta(days=1)).isoformat(),
        "to": (now + timedelta(days=7)).isoformat()})
    assert wide.status_code == 200
    ids = [i["draft_id"] for i in wide.get_json()["items"]]
    assert draft["id"] in ids

    narrow = client.get("/composer/calendar", query_string={
        "from": (now + timedelta(days=3)).isoformat(),
        "to": (now + timedelta(days=4)).isoformat()})
    ids = [i["draft_id"] for i in narrow.get_json()["items"]]
    assert draft["id"] not in ids

    bad = client.get("/composer/calendar", query_string={"from": "soon"})
    assert bad.status_code == 400


# ------------------------------------------------------------ suggestions

def test_suggest_without_persona_is_neutral_and_honest(client, adult_dob):
    register(client, adult_dob)
    resp = client.post("/composer/suggest", json={
        "context": {"type": "topic", "topic": "gardening"}})
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert body["persona"]["formed"] is False
    assert "Train Jax" in body["persona"]["note"]
    assert len(body["suggestions"]) >= 2
    assert all(s["rationale"]["formed"] is False
               for s in body["suggestions"])
    # The suggestions landed in The Lab as a real, editable draft.
    drafts = client.get("/composer/drafts").get_json()["drafts"]
    assert [d["id"] for d in drafts] == [body["draft"]["id"]]
    assert body["draft"]["body"] == body["suggestions"][0]["body"]


def test_suggest_cooling_off_for_a_steady_jax_facing_heat(
        client, adult_dob, app):
    user_id = register(client, adult_dob)
    apply_preset(client, "strategist")  # steadiness 0.80 — high band
    item_id = make_inbox_item(app, user_id, HEATED)
    resp = client.post("/composer/suggest", json={
        "context": {"type": "reply", "inbox_item_id": item_id}})
    assert resp.status_code == 201, resp.get_json()
    suggestions = resp.get_json()["suggestions"]
    variants = [s["rationale"]["variant"] for s in suggestions]
    assert "cooling_off" in variants
    cooling = next(s for s in suggestions
                   if s["rationale"]["variant"] == "cooling_off")
    assert "steadiness" in cooling["rationale"]["hints_used"]
    assert cooling["rationale"]["note"] == "Send this version instead?"
    assert resp.get_json()["persona"]["preset"] == "strategist"


def test_suggest_no_cooling_off_without_steadiness_but_spicier_with_heat(
        client, adult_dob, app):
    user_id = register(client, adult_dob)
    apply_preset(client, "disruptor")  # steadiness mid, heat 0.80 high
    item_id = make_inbox_item(app, user_id, HEATED)
    resp = client.post("/composer/suggest", json={
        "context": {"type": "reply", "inbox_item_id": item_id}})
    assert resp.status_code == 201, resp.get_json()
    variants = [s["rationale"]["variant"]
                for s in resp.get_json()["suggestions"]]
    assert "cooling_off" not in variants
    assert "spicy" in variants


def test_suggest_warm_jax_names_people_and_thanks(client, adult_dob):
    register(client, adult_dob)
    apply_preset(client, "trend-setter")  # warmth 0.85 — high band
    connect_fake(client)
    sync_fake(client)
    inbox = client.get("/inbox", query_string={"kind": "reply"})
    fred = next(i for i in inbox.get_json()["items"]
                if i["author_display_name"] == "Fred")
    resp = client.post("/composer/suggest", json={
        "context": {"type": "reply", "inbox_item_id": fred["id"]}})
    assert resp.status_code == 201, resp.get_json()
    bodies = [s["body"] for s in resp.get_json()["suggestions"]]
    assert any("Fred" in b and ("Thanks" in b or "appreciate" in b)
               for b in bodies)


def test_suggest_pick_loads_text_and_reject_disposes(client, adult_dob):
    register(client, adult_dob)
    resp = client.post("/composer/suggest", json={
        "context": {"type": "prompt", "prompt": "New studio day"}})
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    draft_id = body["draft"]["id"]
    first, second = body["suggestions"][0], body["suggestions"][1]

    picked = client.post(f"/composer/suggestions/{second['id']}/pick")
    assert picked.status_code == 200, picked.get_json()
    assert picked.get_json()["draft"]["body"] == second["body"]
    assert picked.get_json()["suggestion"]["status"] == "approved"

    rejected = client.post(f"/composer/suggestions/{first['id']}/reject")
    assert rejected.status_code == 200
    assert rejected.get_json()["suggestion"]["status"] == "rejected"

    detail = client.get(f"/composer/drafts/{draft_id}").get_json()["draft"]
    assert len(detail["suggestions"]) == 2


def test_suggest_validation(client, adult_dob):
    register(client, adult_dob)
    assert client.post("/composer/suggest", json={
        "context": {"type": "telepathy"}}).status_code == 400
    assert client.post("/composer/suggest", json={
        "context": {"type": "topic"}}).status_code == 400
    assert client.post("/composer/suggest", json={
        "context": {"type": "reply", "inbox_item_id": 4242}}
    ).status_code == 400


# ------------------------------------------------------------ isolation

def test_cross_user_isolation(client, adult_dob):
    register(client, adult_dob, email="owner@example.com")
    draft = make_draft(client)
    suggested = client.post("/composer/suggest", json={
        "context": {"type": "topic", "topic": "gardening"}}).get_json()
    suggestion_id = suggested["suggestions"][0]["id"]

    register(client, adult_dob, email="other@example.com")
    assert client.get(f"/composer/drafts/{draft['id']}").status_code == 404
    assert client.put(f"/composer/drafts/{draft['id']}",
                      json={"body": "Not mine."}).status_code == 404
    assert client.delete(
        f"/composer/drafts/{draft['id']}").status_code == 404
    assert client.post(
        f"/composer/drafts/{draft['id']}/approve").status_code == 404
    assert client.post(f"/composer/drafts/{draft['id']}/schedule",
                       json={"scheduled_for": future_iso()}
                       ).status_code == 404
    assert client.post(
        f"/composer/drafts/{draft['id']}/send").status_code == 404
    assert client.post(
        f"/composer/suggestions/{suggestion_id}/pick").status_code == 404
    assert client.get("/composer/calendar").get_json()["items"] == []
    assert client.get("/composer/drafts").get_json()["drafts"] == []
