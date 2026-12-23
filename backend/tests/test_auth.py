def _register(client, email, dob, password="long-enough-1"):
    return client.post("/auth/register", json={
        "email": email, "password": password,
        "date_of_birth": dob, "terms_accepted": True,
    })


def test_register_login_me_logout(client, adult_dob):
    assert _register(client, "a@example.com", adult_dob).status_code == 201

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.get_json()["email"] == "a@example.com"

    assert client.post("/auth/logout").status_code == 200
    assert client.get("/auth/me").status_code == 401

    bad = client.post("/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    assert bad.status_code == 401

    good = client.post("/auth/login", json={"email": "a@example.com", "password": "long-enough-1"})
    assert good.status_code == 200


def test_register_duplicate_email_rejected(client, adult_dob):
    assert _register(client, "dup@example.com", adult_dob).status_code == 201
    client.post("/auth/logout")
    assert _register(client, "dup@example.com", adult_dob).status_code == 409


def test_register_short_password_rejected(client, adult_dob):
    resp = client.post("/auth/register", json={
        "email": "short@example.com", "password": "short",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 400


def test_password_is_hashed(app, client, adult_dob):
    from app.extensions import db
    from app.models import User

    _register(client, "hash@example.com", adult_dob)
    with app.app_context():
        user = User.query.filter_by(email="hash@example.com").first()
        assert user.password_hash != "long-enough-1"
        assert "long-enough-1" not in user.password_hash


def test_twitter_connect_requires_login(client):
    # The old Social-Hoppa-2 code fell back to a dummy demo user here.
    # Batch 0: no fallback — unauthenticated connect attempts are refused.
    resp = client.get("/auth/twitter/login")
    assert resp.status_code == 401
    resp = client.get("/auth/twitter/callback?state=x&code=y")
    assert resp.status_code == 401
