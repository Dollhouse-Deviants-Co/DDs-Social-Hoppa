from sqlalchemy import text

from app import crypto
from app.extensions import db
from app.models import SocialAccount, User


def test_encrypt_decrypt_round_trip(app):
    with app.app_context():
        token = "x-access-token-1234567890"
        stored = crypto.encrypt_token(token)
        assert stored != token
        assert token not in stored
        assert crypto.decrypt_token(stored) == token


def test_social_account_stores_only_ciphertext(app, client, adult_dob):
    client.post("/auth/register", json={
        "email": "tok@example.com", "password": "long-enough-1",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    secret = "super-secret-refresh-token"
    with app.app_context():
        user = User.query.filter_by(email="tok@example.com").first()
        acct = SocialAccount(user_id=user.id, platform="twitter", platform_user_id="42")
        acct.access_token = "access-token-plaintext"
        acct.refresh_token = secret
        db.session.add(acct)
        db.session.commit()

        # Raw column values in the DB must be ciphertext.
        row = db.session.execute(
            text("SELECT access_token_encrypted, refresh_token_encrypted FROM social_accounts")
        ).fetchone()
        assert "access-token-plaintext" not in row[0]
        assert secret not in row[1]

        # And the properties decrypt back to the originals.
        fresh = SocialAccount.query.first()
        assert fresh.access_token == "access-token-plaintext"
        assert fresh.refresh_token == secret


def test_none_tokens_pass_through(app):
    with app.app_context():
        assert crypto.encrypt_token(None) is None
        assert crypto.decrypt_token(None) is None
