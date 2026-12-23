import pytest
from cryptography.fernet import Fernet

from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    })
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def dob_years_ago(years, extra_days=0):
    from datetime import date, timedelta
    today = date.today()
    try:
        base = today.replace(year=today.year - years)
    except ValueError:  # Feb 29
        base = today.replace(year=today.year - years, day=28)
    return (base - timedelta(days=extra_days)).isoformat()


@pytest.fixture()
def adult_dob():
    return dob_years_ago(30)


@pytest.fixture()
def teen_dob():
    return dob_years_ago(17)


@pytest.fixture()
def underage_dob():
    return dob_years_ago(15)
