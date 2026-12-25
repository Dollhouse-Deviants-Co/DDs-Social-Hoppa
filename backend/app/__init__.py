"""DD's - Social Hoppa' — Flask application factory.

Seeded from Social-Hoppa-2's main.py (Sonja's app factory pattern), cleaned
per the Batch 0 consolidation scope.
"""
import os

from flask import Flask, jsonify

from . import crypto
from .config import load_config
from .extensions import db


def create_app(test_config=None):
    app = Flask(__name__)

    if test_config:
        app.config.update(test_config)
        if "TOKEN_ENCRYPTION_KEY" not in app.config:
            raise RuntimeError("TOKEN_ENCRYPTION_KEY is required (tests must supply one).")
    else:
        load_config(app)

    crypto.init_crypto(app.config["TOKEN_ENCRYPTION_KEY"])

    db.init_app(app)

    from .accessibility import accessibility_bp
    from .auth import auth_bp
    from .composer import composer_bp
    from .connections import connections_bp
    from .dashboard import dashboard_bp
    from .payments.routes import payments_bp
    from .platforms.twitter import twitter_bp
    from .quiz.routes import quiz_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(twitter_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(accessibility_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(connections_bp)
    app.register_blueprint(composer_bp)

    @app.route("/healthz")
    def healthz():
        return jsonify({"ok": True, "app": "DD's - Social Hoppa'"})

    with app.app_context():
        db.create_all()
        # Batch 1: seed the quiz item bank (idempotent — safe every boot).
        from .quiz.seed import seed_quiz_items
        seed_quiz_items()
        # Batch 2: seed the persona preset library (same discipline).
        from .presets_data import seed_presets
        seed_presets()
        # Batch 3: seed the platform capability ledger (same discipline).
        from .platforms.capabilities_seed import seed_capabilities
        seed_capabilities()

    return app


__all__ = ["create_app"]
