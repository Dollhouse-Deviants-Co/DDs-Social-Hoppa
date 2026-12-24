"""Batch 2 — presets, presentation choice, interests, heat placeholder.

Dynamic-first: real HTTP flow through the Flask test client. Covers
auth-required, validation, and happy paths for every new endpoint, plus
the hard rules: presentation is user-chosen only, heat is an honestly
labeled placeholder fed by interest picks (no invented content), and
preset-applied profiles live on the same dimension rulers as quiz ones.
"""
import pytest

from app.extensions import db
from app.i18n import t
from app.models import PersonaProfile, Preset

DIMENSIONS = {
    "boldness", "warmth", "drive", "steadiness", "curiosity",
    "straightness", "heat", "humor", "community_focus", "cadence",
}


def register(client, adult_dob, email="batch2@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


# ---------------------------------------------------------------- presets

def test_presets_require_auth(client):
    assert client.get("/presets").status_code == 401


def test_presets_seeded_three_templates(client, adult_dob, app):
    register(client, adult_dob)
    resp = client.get("/presets")
    assert resp.status_code == 200
    presets = resp.get_json()["presets"]
    assert [p["slug"] for p in presets] == ["strategist", "trend-setter", "disruptor"]
    assert [p["name"] for p in presets] == [
        "The Strategist", "The Trend-Setter", "The Disruptor"]
    for preset in presets:
        # PLAN.md §4 format: all 10 dimension settings + presentation +
        # voice pack + sample lines + do/don't rules.
        assert set(preset["dimension_settings"]) == DIMENSIONS
        assert all(0.0 <= v <= 1.0 for v in preset["dimension_settings"].values())
        assert preset["presentation"]["default"] in (
            "male", "female", "trans-male", "trans-female", "non-binary",
            "gender-fluid", "agender", "ambiguous", "self-describe")
        assert preset["voice_pack"]["street_dictionary"]["drafts"] == "The Lab"
        assert len(preset["sample_lines"]) >= 5
        assert preset["rules"]["do"] and preset["rules"]["dont"]
    with app.app_context():
        assert Preset.query.count() == 3


def test_apply_preset_creates_profile_on_the_same_rulers(client, adult_dob, app):
    user_id = register(client, adult_dob)
    resp = client.post("/presets/strategist/apply", json={})
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert body["profile_version"] == 1
    assert body["presentation"] == "male"  # preset default, user had not chosen
    assert set(body["dimensions"]) == DIMENSIONS
    with app.app_context():
        profile = PersonaProfile.query.filter_by(user_id=user_id).first()
        assert profile is not None
        assert profile.presentation == "male"
        assert {s.dimension for s in profile.scores} == DIMENSIONS


def test_apply_preset_unknown_slug_404(client, adult_dob):
    register(client, adult_dob)
    assert client.post("/presets/nope/apply", json={}).status_code == 404


def test_apply_preset_requires_auth(client):
    assert client.post("/presets/strategist/apply", json={}).status_code == 401


# ------------------------------------------------------------ presentation

def test_presentation_requires_auth(client):
    assert client.get("/persona/presentation").status_code == 401
    assert client.put(
        "/persona/presentation", json={"presentation": "female"}).status_code == 401


def test_presentation_invalid_value_400(client, adult_dob):
    register(client, adult_dob)
    for bad in ("robot", "", None, 42):
        resp = client.put("/persona/presentation", json={"presentation": bad})
        assert resp.status_code == 400, bad


def test_presentation_set_get_and_mirror_onto_profiles(client, adult_dob, app):
    user_id = register(client, adult_dob)
    assert client.get("/persona/presentation").get_json()["presentation"] is None

    resp = client.put("/persona/presentation", json={"presentation": "ambiguous"})
    assert resp.status_code == 200
    assert client.get("/persona/presentation").get_json()["presentation"] == "ambiguous"

    # A profile formed later inherits the standing choice (never inferred).
    client.post("/presets/disruptor/apply", json={})
    with app.app_context():
        profile = PersonaProfile.query.filter_by(user_id=user_id).first()
        assert profile.presentation == "ambiguous"

    # Changing the choice updates live profiles too.
    client.put("/persona/presentation", json={"presentation": "female"})
    with app.app_context():
        db.session.expire_all()
        profile = PersonaProfile.query.filter_by(user_id=user_id).first()
        assert profile.presentation == "female"


def test_presentation_full_identity_list_accepted(client, adult_dob):
    register(client, adult_dob)
    for value in ("male", "female", "trans-male", "trans-female",
                  "non-binary", "gender-fluid", "agender", "ambiguous"):
        resp = client.put("/persona/presentation", json={"presentation": value})
        assert resp.status_code == 200, value
        assert resp.get_json()["presentation"] == value


def test_presentation_self_describe_needs_words(client, adult_dob):
    register(client, adult_dob)
    # No words, no choice — the whole point is the user's own words.
    assert client.put("/persona/presentation",
                      json={"presentation": "self-describe"}).status_code == 400
    assert client.put("/persona/presentation", json={
        "presentation": "self-describe", "presentation_detail": "   ",
    }).status_code == 400

    resp = client.put("/persona/presentation", json={
        "presentation": "self-describe",
        "presentation_detail": "a work in progress, proudly",
    })
    assert resp.status_code == 200
    body = client.get("/persona/presentation").get_json()
    assert body["presentation"] == "self-describe"
    assert body["presentation_detail"] == "a work in progress, proudly"

    # Picking a listed identity afterwards clears the free text.
    client.put("/persona/presentation", json={"presentation": "agender"})
    body = client.get("/persona/presentation").get_json()
    assert body["presentation_detail"] is None


# --------------------------------------------------------------- interests

def test_interests_require_auth(client):
    assert client.get("/interests").status_code == 401
    assert client.post(
        "/interests", json={"kind": "topic", "value": "jazz"}).status_code == 401


def test_interests_validation(client, adult_dob):
    register(client, adult_dob)
    assert client.post(
        "/interests", json={"kind": "planet", "value": "mars"}).status_code == 400
    assert client.post(
        "/interests", json={"kind": "topic", "value": "  "}).status_code == 400
    assert client.post(
        "/interests", json={"kind": "topic", "value": "jazz", "weight": -1}
    ).status_code == 400


def test_interests_add_list_dedupe_remove(client, adult_dob):
    register(client, adult_dob)
    resp = client.post("/interests", json={"kind": "topic", "value": "street photography"})
    assert resp.status_code == 201
    first_id = resp.get_json()["interest"]["id"]

    # Same pick again updates in place — no duplicate rows.
    resp = client.post(
        "/interests", json={"kind": "topic", "value": "street photography", "weight": 2.0})
    assert resp.status_code == 200
    assert resp.get_json()["interest"]["id"] == first_id
    assert resp.get_json()["interest"]["weight"] == 2.0

    client.post("/interests", json={"kind": "format", "value": "video"})
    interests = client.get("/interests").get_json()["interests"]
    assert {(i["kind"], i["value"]) for i in interests} == {
        ("topic", "street photography"), ("format", "video")}

    assert client.delete(f"/interests/{first_id}").status_code == 200
    remaining = client.get("/interests").get_json()["interests"]
    assert [i["value"] for i in remaining] == ["video"]
    assert client.delete(f"/interests/{first_id}").status_code == 404


# -------------------------------------------------------------------- heat

def test_heat_requires_auth(client):
    assert client.get("/heat").status_code == 401


def test_heat_placeholder_empty_state(client, adult_dob):
    register(client, adult_dob)
    body = client.get("/heat").get_json()
    assert body["placeholder"] is True
    assert [lane["key"] for lane in body["lanes"]] == [
        "topics", "conversations", "groups", "people"]
    for lane in body["lanes"]:
        assert lane["status"] == "placeholder"
        assert lane["items"] == []
        assert lane["empty_copy"]  # honest copy, never invented content
    assert body["labels"]["trending"] == "Straight Heat"


def test_heat_topics_lane_fed_by_interest_picks(client, adult_dob):
    register(client, adult_dob)
    client.post("/interests", json={"kind": "topic", "value": "modular synths"})
    client.post("/interests", json={"kind": "format", "value": "video"})
    body = client.get("/heat").get_json()
    topics = body["lanes"][0]
    assert topics["key"] == "topics"
    assert [i["label"] for i in topics["items"]] == ["modular synths"]
    assert topics["items"][0]["source"] == "interest_pick"
    assert topics["empty_copy"] is None
    # Other lanes stay honestly empty — no fake posts anywhere.
    assert all(lane["items"] == [] for lane in body["lanes"][1:])


# --------------------------------------------------------- street dictionary

def test_street_dictionary_copy_keys():
    assert t("street.drafts") == "The Lab"
    assert t("street.analytics") == "The Street Report"
    assert t("street.trending") == "Straight Heat"
    assert t("street.error") == "Signal Glitch"
    assert t("street.high_engagement") == "Moving the Block"
