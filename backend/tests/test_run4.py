"""Add run 4 (Sonja, Dec 23, 2026): amputation LEVELS per limb.

Amputation is specified by level, per limb — partial hand, hand,
partial forearm, below the elbow, at the elbow, partial upper arm,
above the elbow, at the shoulder; and the leg equivalents (partial
foot / foot / partial shin / below the knee / at the knee / partial
thigh / above the knee / at the hip). The four level fields ride the
same /persona/appearance endpoint under the same rules (auth,
invalid → 400, partial updates, options served with plain labels,
never inferred). They coexist with the coarse limb_difference field
(kept as-is) and with the prosthetic fields: a level PLUS a
prosthetic on the same limb is a normal presentation and is never
cross-validated away. The SHOWCASE rule — Jax rendered full and
visible, amputations never cropped, turned away, or hidden — binds
the art phase; here the data and the naming stay specific.
"""
from app.appearance_data import (
    AMPUTATION_ARM,
    AMPUTATION_FIELDS,
    AMPUTATION_LEG,
)

LEVEL_OPTIONS = {
    "amputation_arm_left": AMPUTATION_ARM,
    "amputation_arm_right": AMPUTATION_ARM,
    "amputation_leg_left": AMPUTATION_LEG,
    "amputation_leg_right": AMPUTATION_LEG,
}


def register(client, adult_dob, email="run4@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def test_run4_defaults_are_none(client, adult_dob):
    register(client, adult_dob)
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    for field in AMPUTATION_FIELDS:
        assert appearance[field] == "none"
    # Options are served for all four fields, with plain labels.
    options = client.get("/persona/appearance").get_json()["options"]
    for field, expected in LEVEL_OPTIONS.items():
        assert {o["value"] for o in options[field]} == \
            {slug for slug, _label in expected}
        assert all(o["label"] for o in options[field])


def test_run4_each_field_happy_path(client, adult_dob):
    register(client, adult_dob)
    picks = {
        "amputation_arm_left": "below_elbow",
        "amputation_arm_right": "partial_hand",
        "amputation_leg_left": "at_hip",
        "amputation_leg_right": "partial_foot",
    }
    resp = client.put("/persona/appearance", json=picks)
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    for field, slug in picks.items():
        assert appearance[field] == slug
    # Partial update: one level changes, the other three stay.
    resp = client.put("/persona/appearance", json={
        "amputation_arm_left": "at_shoulder",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["amputation_arm_left"] == "at_shoulder"
    assert appearance["amputation_arm_right"] == "partial_hand"
    assert appearance["amputation_leg_left"] == "at_hip"
    # And it all persists.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["amputation_arm_left"] == "at_shoulder"
    assert appearance["amputation_leg_right"] == "partial_foot"


def test_run4_every_level_is_accepted(client, adult_dob):
    register(client, adult_dob)
    for field, options in LEVEL_OPTIONS.items():
        for slug, _label in options:
            resp = client.put("/persona/appearance", json={field: slug})
            assert resp.status_code == 200, (field, slug)
            assert resp.get_json()["appearance"][field] == slug


def test_run4_validation_rejects_bad_values(client, adult_dob):
    register(client, adult_dob)
    for field, bad in (
        ("amputation_arm_left", "wrist"),         # not a named level
        ("amputation_arm_right", "below_knee"),   # a leg level, not arm
        ("amputation_leg_left", "below_elbow"),   # an arm level, not leg
        ("amputation_leg_right", "shin"),
        ("amputation_arm_left", "stump"),         # never the wording
        ("amputation_leg_left", ""),
    ):
        resp = client.put("/persona/appearance", json={field: bad})
        assert resp.status_code == 400, (field, bad, resp.get_json())
    # Nothing from the rejected writes stuck.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    for field in AMPUTATION_FIELDS:
        assert appearance[field] == "none"


def test_run4_level_plus_prosthetic_same_limb_persists(client, adult_dob):
    """A level and a prosthetic on the SAME limb is a normal
    presentation — both persist, alongside the coarse limb
    difference. Nothing cross-validates any of it away."""
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "amputation_arm_left": "below_elbow",
        "prosthetic_arm_left": "prosthetic",
        "limb_difference": "arm_left",
        "amputation_leg_right": "above_knee",
        "prosthetic_leg_right": "prosthetic",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["amputation_arm_left"] == "below_elbow"
    assert appearance["prosthetic_arm_left"] == "prosthetic"
    assert appearance["limb_difference"] == "arm_left"
    assert appearance["amputation_leg_right"] == "above_knee"
    assert appearance["prosthetic_leg_right"] == "prosthetic"
    # And it persists on a fresh read.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["amputation_arm_left"] == "below_elbow"
    assert appearance["prosthetic_arm_left"] == "prosthetic"
    assert appearance["amputation_leg_right"] == "above_knee"
