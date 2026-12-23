from datetime import date

from app.age_gate import age_tier, compute_age


def test_compute_age_birthday_boundary():
    dob = date(2000, 6, 15)
    assert compute_age(dob, today=date(2016, 6, 14)) == 15
    assert compute_age(dob, today=date(2016, 6, 15)) == 16


def test_tiers():
    today = date(2026, 12, 23)
    assert age_tier(date(2011, 1, 1), today=today) == "under"   # 15
    assert age_tier(date(2010, 1, 1), today=today) == "teen"    # 16
    assert age_tier(date(2009, 1, 1), today=today) == "teen"    # 17
    assert age_tier(date(2008, 1, 1), today=today) == "adult"   # 18


def test_register_under_16_rejected(client, underage_dob):
    resp = client.post("/auth/register", json={
        "email": "kid@example.com", "password": "long-enough-1",
        "date_of_birth": underage_dob, "terms_accepted": True,
    })
    assert resp.status_code == 403
    # And no account exists to log into.
    login = client.post("/auth/login", json={
        "email": "kid@example.com", "password": "long-enough-1",
    })
    assert login.status_code == 401


def test_register_teen_flagged(client, teen_dob):
    resp = client.post("/auth/register", json={
        "email": "teen@example.com", "password": "long-enough-1",
        "date_of_birth": teen_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201
    assert resp.get_json()["teen_tier"] is True


def test_register_adult_not_flagged(client, adult_dob):
    resp = client.post("/auth/register", json={
        "email": "adult@example.com", "password": "long-enough-1",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201
    assert resp.get_json()["teen_tier"] is False
