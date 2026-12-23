"""Configuration from environment variables only (per docs/global_rules.md).

Security rules for Batch 0:
- No insecure fallback secrets. FLASK_SECRET_KEY and TOKEN_ENCRYPTION_KEY are
  REQUIRED; the app refuses to boot without them (Social-Hoppa-2 shipped a
  hardcoded 'dev-key-only-not-for-prod' fallback — removed on consolidation).
"""
import os


class ConfigError(RuntimeError):
    pass


def load_config(app):
    database_uri = os.environ.get("DATABASE_URL", "sqlite:///social_hoppa_dev.db")
    # Heroku-style 'postgres://' vs SQLAlchemy-required 'postgresql://' (from Social-Hoppa-2).
    if database_uri.startswith("postgres://"):
        database_uri = database_uri.replace("postgres://", "postgresql://", 1)

    secret_key = os.environ.get("FLASK_SECRET_KEY")
    if not secret_key:
        raise ConfigError(
            "FLASK_SECRET_KEY is not set. Refusing to boot with an insecure default. "
            "See .env.example."
        )

    token_key = os.environ.get("TOKEN_ENCRYPTION_KEY")
    if not token_key:
        raise ConfigError(
            "TOKEN_ENCRYPTION_KEY is not set. OAuth tokens must be encrypted at rest; "
            "refusing to boot without a key. See .env.example."
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = secret_key
    app.config["TOKEN_ENCRYPTION_KEY"] = token_key

    # Payments (Batch 1.75). Optional at boot: the app must run before
    # Stripe onboarding exists. Provider defaults to the fake provider for
    # dev; production selects "stripe" once keys are configured. Secrets
    # come from env only — never from code, never committed.
    app.config["PAYMENT_PROVIDER"] = os.environ.get("PAYMENT_PROVIDER", "fake")
    app.config["STRIPE_SECRET_KEY"] = os.environ.get("STRIPE_SECRET_KEY")
    app.config["STRIPE_PUBLISHABLE_KEY"] = os.environ.get("STRIPE_PUBLISHABLE_KEY")
    app.config["STRIPE_WEBHOOK_SECRET"] = os.environ.get("STRIPE_WEBHOOK_SECRET")
    app.config["FAKE_PAYMENT_WEBHOOK_SECRET"] = os.environ.get(
        "FAKE_PAYMENT_WEBHOOK_SECRET", "fake-webhook-secret"
    )
