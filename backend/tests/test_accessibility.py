"""Batch 1.75 — accessibility settings API tests (Sensory Suite as data)."""
from app.accessibility import DEFAULTS


def _register(client, dob, email="a11y@example.com"):
    resp = client.post("/auth/register", json={
        "email": email,
        "password": "correct horse battery",
        "date_of_birth": dob,
        "terms_accepted": True,
    })
    assert resp.status_code == 201
    return resp.get_json()["id"]


def test_settings_require_login(client):
    assert client.get("/accessibility/settings").status_code == 401
    assert client.put("/accessibility/settings", json={}).status_code == 401


def test_defaults_match_sop_for_new_user(client, adult_dob):
    _register(client, adult_dob)
    resp = client.get("/accessibility/settings")
    assert resp.status_code == 200
    settings = resp.get_json()["settings"]
    assert settings == DEFAULTS
    # SOP spot-checks: tooltips ON at ~500ms, scrollbars ON at 50px.
    assert settings["tooltips_enabled"] is True
    assert settings["tooltip_delay_ms"] == 500
    assert settings["scrollbar_enabled"] is True
    assert settings["scrollbar_width"] == 50
    assert settings["palette"] == "standard"
    palettes = resp.get_json()["palettes"]
    assert palettes == [
        "standard", "deuteranomaly", "protanomaly", "deuteranopia",
        "protanopia", "tritanomaly", "tritanopia", "achromatopsia",
    ]


def test_put_persists_and_round_trips(client, adult_dob):
    _register(client, adult_dob)
    resp = client.put("/accessibility/settings", json={
        "palette": "achromatopsia",
        "scrollbar_width": 64,
        "tooltips_enabled": False,
        "safe_motion": True,
        "text_scale": 1.25,
    })
    assert resp.status_code == 200
    settings = resp.get_json()["settings"]
    assert settings["palette"] == "achromatopsia"
    assert settings["scrollbar_width"] == 64
    assert settings["tooltips_enabled"] is False
    assert settings["safe_motion"] is True
    assert settings["text_scale"] == 1.25
    # Untouched keys keep their values; a fresh GET sees the same state.
    assert settings["tooltip_delay_ms"] == 500
    again = client.get("/accessibility/settings").get_json()["settings"]
    assert again == settings


def test_put_rejects_invalid_values(client, adult_dob):
    _register(client, adult_dob)
    assert client.put("/accessibility/settings",
                      json={"palette": "rainbow"}).status_code == 400
    assert client.put("/accessibility/settings",
                      json={"scrollbar_width": 10}).status_code == 400
    assert client.put("/accessibility/settings",
                      json={"scrollbar_width": 100}).status_code == 400
    assert client.put("/accessibility/settings",
                      json={"tooltips_enabled": "yes"}).status_code == 400
    assert client.put("/accessibility/settings",
                      json={"nonsense_key": 1}).status_code == 400


def test_teen_tier_user_has_settings_too(client, teen_dob):
    _register(client, teen_dob, email="teen@example.com")
    resp = client.put("/accessibility/settings", json={"palette": "deuteranopia"})
    assert resp.status_code == 200
    assert resp.get_json()["settings"]["palette"] == "deuteranopia"


def test_settings_are_per_user(client, adult_dob, teen_dob):
    _register(client, adult_dob, email="one@example.com")
    client.put("/accessibility/settings", json={"palette": "tritanopia"})
    client.post("/auth/logout")
    _register(client, teen_dob, email="two@example.com")
    settings = client.get("/accessibility/settings").get_json()["settings"]
    assert settings["palette"] == "standard"
