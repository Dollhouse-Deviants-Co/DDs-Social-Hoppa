from app.extensions import db

EXPECTED_TABLES = {
    "users", "social_accounts",
    "quiz_items", "quiz_answers", "persona_profiles", "dimension_scores",
    "presets", "interests",
    "posts", "scheduled_posts", "platform_posts", "draft_suggestions",
    "interaction_signals", "platform_capabilities",
}


def test_all_tables_create(app):
    with app.app_context():
        tables = set(db.metadata.tables.keys())
        missing = EXPECTED_TABLES - tables
        assert not missing, f"missing tables: {missing}"
        # And they exist in the live database, not just metadata.
        live = {row[0] for row in db.session.execute(
            db.text("SELECT name FROM sqlite_master WHERE type='table'")
        )}
        assert EXPECTED_TABLES <= live


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True
