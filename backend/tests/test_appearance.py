"""Jax fur appearance — Batch 2 follow-on (Sonja, Dec 23, 2026).

Fur base / pattern / markings / eye color are a detailed USER CHOICE
grounded in real rabbit coats (app/appearance_data.py), stored on the
user, served and set through GET/PUT /persona/appearance. Covers auth,
defaults, validation, partial updates, and persistence. Appearance is
never inferred: a fresh user gets the ordinary-coat defaults no matter
what they answered anywhere else. Each eye is also its own choice
(eye_color_left / eye_color_right): heterochromia — two different
colored eyes — happens in nature, in bunnies and in people, and
nobody gets left out (Sonja, Dec 23, 2026).
"""
from app.appearance_data import (
    APPEARANCE_FIELDS,
    BODY_FIELDS,
    EXTRA_DEVICES,
    appearance_defaults,
)

ENUM_FIELDS = {**APPEARANCE_FIELDS, **BODY_FIELDS}


def full_defaults():
    """The whole appearance payload on a fresh user: the ordinary
    coat, both eyes brown, no heterochromia."""
    return {
        **appearance_defaults(),
        "eye_color_left": "brown", "eye_color_right": "brown",
        "heterochromia": False,
    }


def register(client, adult_dob, email="fur@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def test_appearance_requires_auth(client):
    assert client.get("/persona/appearance").status_code == 401
    assert client.put(
        "/persona/appearance", json={"fur_base": "black"}).status_code == 401


def test_appearance_defaults_are_the_ordinary_coat(client, adult_dob):
    register(client, adult_dob)
    resp = client.get("/persona/appearance")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["appearance"] == full_defaults()
    assert body["appearance"] == {
        "fur_base": "black", "fur_pattern": "self",
        "markings": "none", "eye_color": "brown",
        "eye_color_left": "brown", "eye_color_right": "brown",
        "heterochromia": False,
        "ears": "upright", "mobility_aid": "none",
        "limb_difference": "none", "arm_position": "natural",
        "vision_presentation": "sighted",
        "hearing_left": "none", "hearing_right": "none",
        "down_syndrome_features": False,
        "dental": "none", "corrective_eyewear": "none",
        "prosthetic_arm_left": "none", "prosthetic_arm_right": "none",
        "prosthetic_leg_left": "none", "prosthetic_leg_right": "none",
        "amputation_arm_left": "none", "amputation_arm_right": "none",
        "amputation_leg_left": "none", "amputation_leg_right": "none",
        "communication_aid": "none", "assistance_dog": False,
        "hemiparesis": "none", "facial_droop": "not_shown",
        "arm_limp_left": False, "arm_limp_right": False,
        "extra_devices": [],
    }
    # Options are served for every enum field, with plain labels —
    # plus the extra-devices multi-select list under its own key.
    assert set(body["options"]) == set(ENUM_FIELDS) | {"extra_devices"}
    for field, options in body["options"].items():
        if field == "extra_devices":
            assert {o["value"] for o in options} == \
                {s for s, _ in EXTRA_DEVICES}
            continue
        slugs = {o["value"] for o in options}
        assert {s for s, _ in ENUM_FIELDS[field][0]} == slugs
        assert all(o["label"] for o in options)


def test_appearance_happy_path_full_and_partial(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "fur_base": "white-rew", "fur_pattern": "self",
        "markings": "none", "eye_color": "red",
    })
    assert resp.status_code == 200
    assert resp.get_json()["appearance"] == {
        **full_defaults(),
        "fur_base": "white-rew", "fur_pattern": "self",
        "markings": "none", "eye_color": "red",
        "eye_color_left": "red", "eye_color_right": "red",
        "heterochromia": False,
    }
    # Partial update: only the named fields change.
    resp = client.put("/persona/appearance", json={
        "fur_base": "black", "markings": "face-splotches",
    })
    assert resp.status_code == 200
    assert resp.get_json()["appearance"] == {
        **full_defaults(),
        "fur_base": "black", "fur_pattern": "self",
        "markings": "face-splotches", "eye_color": "red",
        "eye_color_left": "red", "eye_color_right": "red",
        "heterochromia": False,
    }
    # And it persists.
    resp = client.get("/persona/appearance")
    assert resp.get_json()["appearance"]["markings"] == "face-splotches"
    assert resp.get_json()["appearance"]["eye_color"] == "red"


def test_appearance_validation_rejects_fantasy(client, adult_dob):
    register(client, adult_dob)
    for field, bad in (
        ("fur_base", "purple"),          # no fantasy colors
        ("fur_base", "rainbow"),
        ("fur_pattern", "striped"),
        ("markings", "stars"),
        ("eye_color", "green"),
        ("eye_color", "violet"),
        ("eye_color_left", "green"),
        ("eye_color_right", "violet"),
    ):
        resp = client.put("/persona/appearance", json={field: bad})
        assert resp.status_code == 400, (field, bad, resp.get_json())
    # Nothing from the rejected writes stuck.
    assert client.get("/persona/appearance").get_json()["appearance"] == \
        full_defaults()


def test_appearance_rejects_unknown_fields_and_empty_body(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={"fur_color": "black"})
    assert resp.status_code == 400
    resp = client.put("/persona/appearance", json={})
    assert resp.status_code == 400


def test_heterochromia_two_different_eyes(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "eye_color_left": "blue", "eye_color_right": "red",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["eye_color_left"] == "blue"
    assert appearance["eye_color_right"] == "red"
    assert appearance["heterochromia"] is True
    # No single matched color to read back while the eyes differ.
    assert appearance["eye_color"] is None
    # And it persists.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["eye_color_left"] == "blue"
    assert appearance["eye_color_right"] == "red"
    assert appearance["heterochromia"] is True


def test_heterochromia_single_side_keeps_the_other_eye(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={"eye_color_right": "blue"})
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["eye_color_left"] == "brown"   # untouched default
    assert appearance["eye_color_right"] == "blue"
    assert appearance["heterochromia"] is True


def test_eye_color_sets_both_eyes_and_clears_heterochromia(client, adult_dob):
    register(client, adult_dob)
    client.put("/persona/appearance", json={
        "eye_color_left": "blue", "eye_color_right": "red",
    })
    resp = client.put("/persona/appearance", json={"eye_color": "amber"})
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["eye_color_left"] == "amber"
    assert appearance["eye_color_right"] == "amber"
    assert appearance["eye_color"] == "amber"
    assert appearance["heterochromia"] is False


def test_appearance_every_grounded_option_is_accepted(client, adult_dob):
    register(client, adult_dob)
    for field, (options, _default) in APPEARANCE_FIELDS.items():
        for slug, _label in options:
            resp = client.put("/persona/appearance", json={field: slug})
            assert resp.status_code == 200, (field, slug)
            assert resp.get_json()["appearance"][field] == slug


# --- Body & devices (Add run 2, Sonja Dec 23, 2026) --------------------
# Ears, mobility aids, limb difference, fixed arm position, vision
# presentation, per-side hearing devices, and opt-in Down syndrome
# features are first-class representation choices in the base build —
# the avatar has to be able to represent the user.

def test_body_and_devices_happy_path(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "ears": "lop",
        "mobility_aid": "power_wheelchair_sip_puff",
        "limb_difference": "leg_left",
        "arm_position": "fixed_right",
        "vision_presentation": "blind_sunglasses",
        "hearing_left": "cochlear_implant",
        "hearing_right": "hearing_aid",
        "down_syndrome_features": True,
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["ears"] == "lop"
    assert appearance["mobility_aid"] == "power_wheelchair_sip_puff"
    assert appearance["limb_difference"] == "leg_left"
    assert appearance["arm_position"] == "fixed_right"
    assert appearance["vision_presentation"] == "blind_sunglasses"
    assert appearance["hearing_left"] == "cochlear_implant"
    assert appearance["hearing_right"] == "hearing_aid"
    assert appearance["down_syndrome_features"] is True
    # Partial update: one field changes, the rest stay.
    resp = client.put("/persona/appearance", json={"mobility_aid": "walker"})
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["mobility_aid"] == "walker"
    assert appearance["ears"] == "lop"
    assert appearance["down_syndrome_features"] is True
    # And it all persists.
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["mobility_aid"] == "walker"
    assert appearance["hearing_left"] == "cochlear_implant"


def test_hearing_sides_are_independent(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "hearing_right": "cochlear_implant",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["hearing_left"] == "none"        # untouched default
    assert appearance["hearing_right"] == "cochlear_implant"


def test_body_every_option_is_accepted(client, adult_dob):
    register(client, adult_dob)
    for field, (options, _default) in BODY_FIELDS.items():
        for slug, _label in options:
            resp = client.put("/persona/appearance", json={field: slug})
            assert resp.status_code == 200, (field, slug)
            assert resp.get_json()["appearance"][field] == slug


def test_body_validation_rejects_bad_values(client, adult_dob):
    register(client, adult_dob)
    for field, bad in (
        ("ears", "floppy"),
        ("mobility_aid", "skateboard"),
        ("limb_difference", "arm_both"),
        ("arm_position", "stuck"),
        ("vision_presentation", "blind"),
        ("hearing_left", "earbuds"),
        ("hearing_right", "implant"),
        ("down_syndrome_features", "yes"),     # must be a real boolean
        ("down_syndrome_features", 1),
    ):
        resp = client.put("/persona/appearance", json={field: bad})
        assert resp.status_code == 400, (field, bad, resp.get_json())
    # Nothing from the rejected writes stuck.
    assert client.get("/persona/appearance").get_json()["appearance"] == \
        full_defaults()
