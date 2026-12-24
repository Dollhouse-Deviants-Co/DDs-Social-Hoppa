"""Add run 3 (Sonja, Dec 23, 2026): corrective items, prosthetics,
extra devices, and the representation request channel.

The "boring" real stuff — dental braces / clear aligners, corrective
glasses, a prosthetic per limb, an assistance dog, communication
aids, and a multi-select of further devices — rides the same
/persona/appearance endpoint under the same rules (auth, invalid →
400, partial updates, never inferred). A limb may carry BOTH a limb
difference and a prosthetic; the fields never cross-validate each
other away. And when a device or representation isn't listed at all,
there is a real place to ask: POST /representation-requests stores
the ask, GET lists back ONLY the caller's own, with honest statuses.
"""
from app.appearance_data import EXTRA_DEVICES
from app.models import RepresentationRequest
from app.extensions import db


def register(client, adult_dob, email="run3@example.com"):
    resp = client.post("/auth/register", json={
        "email": email, "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


# --- Corrective items, prosthetics, extra devices -----------------------

def test_run3_defaults(client, adult_dob):
    register(client, adult_dob)
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["dental"] == "none"
    assert appearance["corrective_eyewear"] == "none"
    assert appearance["prosthetic_arm_left"] == "none"
    assert appearance["prosthetic_arm_right"] == "none"
    assert appearance["prosthetic_leg_left"] == "none"
    assert appearance["prosthetic_leg_right"] == "none"
    assert appearance["communication_aid"] == "none"
    assert appearance["assistance_dog"] is False
    assert appearance["extra_devices"] == []


def test_run3_happy_path_and_persistence(client, adult_dob):
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "dental": "metal_braces_both",
        "corrective_eyewear": "glasses",
        "prosthetic_arm_left": "prosthetic",
        "prosthetic_leg_right": "prosthetic",
        "communication_aid": "aac_tablet",
        "assistance_dog": True,
        "extra_devices": ["insulin_pump", "cgm_sensor"],
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["dental"] == "metal_braces_both"
    assert appearance["corrective_eyewear"] == "glasses"
    assert appearance["prosthetic_arm_left"] == "prosthetic"
    assert appearance["prosthetic_arm_right"] == "none"
    assert appearance["prosthetic_leg_right"] == "prosthetic"
    assert appearance["communication_aid"] == "aac_tablet"
    assert appearance["assistance_dog"] is True
    assert appearance["extra_devices"] == ["insulin_pump", "cgm_sensor"]
    # Partial update leaves the rest alone, and it all persists.
    resp = client.put("/persona/appearance", json={"dental": "clear_aligners"})
    assert resp.status_code == 200
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["dental"] == "clear_aligners"
    assert appearance["prosthetic_arm_left"] == "prosthetic"
    assert appearance["assistance_dog"] is True


def test_prosthetic_coexists_with_limb_difference(client, adult_dob):
    """A limb can carry both a difference and a prosthetic — the
    prosthetic is how many people present; never validated away."""
    register(client, adult_dob)
    resp = client.put("/persona/appearance", json={
        "limb_difference": "arm_left",
        "prosthetic_arm_left": "prosthetic",
    })
    assert resp.status_code == 200
    appearance = resp.get_json()["appearance"]
    assert appearance["limb_difference"] == "arm_left"
    assert appearance["prosthetic_arm_left"] == "prosthetic"


def test_run3_validation_rejects_bad_values(client, adult_dob):
    register(client, adult_dob)
    for field, bad in (
        ("dental", "grillz"),
        ("corrective_eyewear", "contacts"),
        ("prosthetic_arm_left", "hook"),        # dated slang, not an option
        ("prosthetic_leg_right", "peg_leg"),
        ("communication_aid", "telepathy"),
        ("assistance_dog", "yes"),              # must be a real boolean
        ("assistance_dog", 1),
    ):
        resp = client.put("/persona/appearance", json={field: bad})
        assert resp.status_code == 400, (field, bad, resp.get_json())
    appearance = client.get("/persona/appearance").get_json()["appearance"]
    assert appearance["dental"] == "none"
    assert appearance["assistance_dog"] is False


def test_extra_devices_dedupe_and_full_list(client, adult_dob):
    register(client, adult_dob)
    every = [slug for slug, _label in EXTRA_DEVICES]
    resp = client.put("/persona/appearance", json={
        "extra_devices": every + ["insulin_pump", "oxygen_cannula"],
    })
    assert resp.status_code == 200
    # Duplicates collapse, first-seen order kept.
    assert resp.get_json()["appearance"]["extra_devices"] == every
    # Clearing the list is a choice too.
    resp = client.put("/persona/appearance", json={"extra_devices": []})
    assert resp.status_code == 200
    assert resp.get_json()["appearance"]["extra_devices"] == []


def test_extra_devices_rejects_unknown_and_non_list(client, adult_dob):
    register(client, adult_dob)
    for bad in (
        ["jetpack"],                       # unknown slug
        ["insulin_pump", "hoverboard"],    # one bad entry poisons the write
        "insulin_pump",                    # not a list
        [42],                              # not a slug at all
    ):
        resp = client.put("/persona/appearance", json={"extra_devices": bad})
        assert resp.status_code == 400, (bad, resp.get_json())
    assert client.get("/persona/appearance").get_json()["appearance"][
        "extra_devices"] == []


def test_aligner_option_carries_country_help_not_a_restriction(client, adult_dob):
    register(client, adult_dob)
    options = client.get("/persona/appearance").get_json()["options"]
    aligner = next(o for o in options["dental"]
                   if o["value"] == "clear_aligners")
    assert "help" in aligner and "country" in aligner["help"]
    # And the choice itself is wide open — help text is information.
    resp = client.put("/persona/appearance", json={"dental": "clear_aligners"})
    assert resp.status_code == 200


# --- Representation requests ---------------------------------------------

def test_requests_require_auth(client):
    assert client.get("/representation-requests").status_code == 401
    assert client.post("/representation-requests", json={
        "category": "bug", "title": "x"}).status_code == 401


def test_request_create_defaults_and_list_back(client, adult_dob):
    register(client, adult_dob)
    resp = client.post("/representation-requests", json={
        "category": "assistive_device",
        "title": "Eye-gaze communication device",
        "details": "I communicate by looking at letters on a screen.",
    })
    assert resp.status_code == 201
    created = resp.get_json()["request"]
    assert created["category"] == "assistive_device"
    assert created["category_label"] == "Assistive device"
    assert created["title"] == "Eye-gaze communication device"
    assert created["details"].startswith("I communicate")
    assert created["status"] == "received"          # honest default
    assert created["status_label"] == "Received"
    assert created["created_at"]
    # Listed back to its owner, newest first, with the form options.
    body = client.get("/representation-requests").get_json()
    assert [r["id"] for r in body["requests"]] == [created["id"]]
    assert {c["value"] for c in body["categories"]} == {
        "assistive_device", "representation", "bug", "other"}
    assert {s["value"] for s in body["statuses"]} == {
        "received", "in_review", "planned", "added", "declined"}


def test_request_details_optional(client, adult_dob):
    register(client, adult_dob)
    resp = client.post("/representation-requests", json={
        "category": "representation", "title": "Vitiligo markings",
    })
    assert resp.status_code == 201
    assert resp.get_json()["request"]["details"] == ""


def test_request_validation(client, adult_dob):
    register(client, adult_dob)
    for payload in (
        {"category": "complaint", "title": "Nope"},        # bad category
        {"category": "bug"},                               # title missing
        {"category": "bug", "title": "   "},               # title blank
        {"category": "bug", "title": "x" * 121},           # title too long
        {"category": "bug", "title": "ok", "details": "y" * 2001},
        {"category": "bug", "title": "ok", "details": 42},
    ):
        resp = client.post("/representation-requests", json=payload)
        assert resp.status_code == 400, (payload, resp.get_json())
    # Nothing from the rejected writes was stored.
    assert client.get("/representation-requests").get_json()["requests"] == []


def test_requests_are_private_to_their_owner(client, adult_dob, app):
    register(client, adult_dob, email="owner@example.com")
    client.post("/representation-requests", json={
        "category": "assistive_device", "title": "My one-off device",
    })
    # A second user sees their own (empty) list — never the first user's.
    client.post("/auth/logout")
    register(client, adult_dob, email="other@example.com")
    body = client.get("/representation-requests").get_json()
    assert body["requests"] == []
    # And the row itself belongs to the first user.
    with app.app_context():
        rows = RepresentationRequest.query.all()
        assert len(rows) == 1 and rows[0].title == "My one-off device"


def test_request_status_words_are_served_honestly(client, adult_dob, app):
    register(client, adult_dob)
    client.post("/representation-requests", json={
        "category": "other", "title": "Something nobody listed",
    })
    # Simulate a review pass moving the status; the list must report
    # the stored status and its plain label, never a promise.
    with app.app_context():
        row = RepresentationRequest.query.first()
        row.status = "in_review"
        db.session.commit()
    body = client.get("/representation-requests").get_json()
    assert body["requests"][0]["status"] == "in_review"
    assert body["requests"][0]["status_label"] == "In review"
