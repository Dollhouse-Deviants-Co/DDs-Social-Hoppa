"""Add run 5 (Sonja, Dec 23, 2026): STROKE / one-sided weakness.

A stroke can hit at almost any age, and the whole left or right side
— face and body — can go limp and unusable. The representation:
hemiparesis (none / left / right) for the weak side, a totally
RELAXED (limp) arm per side as its own boolean — independent of the
hemiparesis side and distinct from arm_position's fixed/held states,
because limp and stuck are different bodies — and facial_droop
portrayal (not_shown / subtle / shown), which is the user's call
ONLY: not_shown is the default and nothing ever imposes it, because
the face can be a sore subject. All four fields ride the same
/persona/appearance endpoint under the same rules (auth, invalid →
400, non-boolean → 400, partial updates, options served with plain
labels, never inferred).
"""
from app.appearance_data import FACIAL_DROOP, HEMIPARESIS, LIMP_ARM_FIELDS

RUN5_FIELDS = ("hemiparesis", "facial_droop") + LIMP_ARM_FIELDS


def register(client, adult_dob, email="run5@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def test_run5_defaults(client, adult_dob):
    register(client, adult_dob)
    body = client.get("/persona/appearance").get_json()
    appearance = body["appearance"]
    # The face defaults to NOT shown — the user's call, never imposed.
    assert appearance["hemiparesis"] == "none"
    assert appearance["facial_droop"] == "not_shown"
    assert appearance["arm_limp_left"] is False
    assert appearance["arm_limp_right"] is False
    # Options are served for both enum fields, with plain labels.
    for field, expected in (("hemiparesis", HEMIPARESIS),
                            ("facial_droop", FACIAL_DROOP)):
        assert {o["value"] for o in body["options"][field]} == \
            {slug for slug, _label in expected}
        assert all(o["label"] for o in body["options"][field])


def test_run5_happy_paths_and_partial_updates(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "hemiparesis": "left",
        "arm_limp_left": True,
        "facial_droop": "subtle",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["hemiparesis"] == "left"
    assert appearance["arm_limp_left"] is True
    assert appearance["arm_limp_right"] is False
    assert appearance["facial_droop"] == "subtle"
    # Partial update: one field changes, the rest stay.
    resp = client.put("/persona/appearance", json={
        "facial_droop": "shown",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["facial_droop"] == "shown"
    assert appearance["hemiparesis"] == "left"
    assert appearance["arm_limp_left"] is True
    # Every hemiparesis side and facial choice is accepted.
    for slug, _label in HEMIPARESIS:
        resp = client.put("/persona/appearance", json={
            "hemiparesis": slug})
        assert resp.status_code == 200, slug
    for slug, _label in FACIAL_DROOP:
        resp = client.put("/persona/appearance", json={
            "facial_droop": slug})
        assert resp.status_code == 200, slug
        assert resp.get_json()["appearance"]["facial_droop"] == slug
    # And it all persists on a fresh read.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["hemiparesis"] == "right"
    assert appearance["facial_droop"] == "shown"
    assert appearance["arm_limp_left"] is True


def test_run5_invalid_values_rejected(client, adult_dob):
    register(client, adult_dob)
    for field, bad in (
        ("hemiparesis", "both"),        # a side, not both
        ("hemiparesis", "all"),
        ("hemiparesis", "weak"),        # a state, not a side
        ("hemiparesis", ""),
        ("facial_droop", "hidden"),     # the slug is not_shown
        ("facial_droop", "yes"),
        ("facial_droop", "pronounced"),  # not a named portrayal
        ("facial_droop", ""),
    ):
        resp = client.put("/persona/appearance", json={field: bad})
        assert resp.status_code == 400, (field, bad, resp.get_json())
    # Nothing from the rejected writes stuck.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["hemiparesis"] == "none"
    assert appearance["facial_droop"] == "not_shown"


def test_run5_non_boolean_limp_arms_rejected(client, adult_dob):
    register(client, adult_dob)
    for field in LIMP_ARM_FIELDS:
        for bad in ("yes", "true", 1, 0, None, ["true"]):
            resp = client.put("/persona/appearance", json={field: bad})
            assert resp.status_code == 400, (field, bad, resp.get_json())
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["arm_limp_left"] is False
    assert appearance["arm_limp_right"] is False


def test_run5_combined_hemiparesis_limp_and_face(client, adult_dob):
    """The full picture at once: one weak side, its arm limp, and the
    face portrayed the way the user chose — all persist together.
    The limp arm is also independent of the hemiparesis side: a limp
    right arm alongside left-side weakness is the user's body to
    describe, and nothing cross-validates it away."""
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "hemiparesis": "left",
        "arm_limp_left": True,
        "arm_limp_right": True,
        "facial_droop": "subtle",
        "arm_position": "natural",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["hemiparesis"] == "left"
    assert appearance["arm_limp_left"] is True
    assert appearance["arm_limp_right"] is True
    assert appearance["facial_droop"] == "subtle"
    # Limp is distinct from fixed: the arm stays limp AND natural,
    # not quietly converted into a fixed-position arm.
    assert appearance["arm_position"] == "natural"
    # And it persists on a fresh read.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["hemiparesis"] == "left"
    assert appearance["arm_limp_left"] is True
    assert appearance["arm_limp_right"] is True
    assert appearance["facial_droop"] == "subtle"
