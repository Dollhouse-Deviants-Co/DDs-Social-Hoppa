"""Batch 1 — quiz engine tests (dynamic-first: real HTTP flow through the
Flask test client, scoring checked against hand-computed fixtures)."""
import re
from datetime import date, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import PersonaProfile, QuizAnswer, QuizItem, User
from app.quiz import routes as quiz_routes
from tests.conftest import dob_years_ago


@pytest.fixture(autouse=True)
def _clear_served_history():
    quiz_routes._last_served.clear()
    yield
    quiz_routes._last_served.clear()


def register(client, adult_dob, email="quiz@example.com", password="password123"):
    resp = client.post("/auth/register", json={
        "email": email, "password": password, "date_of_birth": adult_dob,
        "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["id"]


def item_by_text(app, text):
    with app.app_context():
        item = QuizItem.query.filter_by(text=text).first()
        return item.id, item.keyed_direction, item.dimension


def answer(client, item_id, stance, response):
    return client.post("/quiz/answers", json={
        "item_id": item_id, "stance": stance, "response": response,
    })


def answer_max(client, app, item_id, stance):
    """Answer so the keyed value is 5 (dimension-maximizing)."""
    with app.app_context():
        keyed = db.session.get(QuizItem, item_id).keyed_direction
    return answer(client, item_id, stance, 5 if keyed > 0 else 1)


def answer_min(client, app, item_id, stance):
    with app.app_context():
        keyed = db.session.get(QuizItem, item_id).keyed_direction
    return answer(client, item_id, stance, 1 if keyed > 0 else 5)


def items_of(app, dimension, limit=None):
    with app.app_context():
        q = (QuizItem.query.filter_by(dimension=dimension)
             .order_by(QuizItem.information_rank.desc()))
        rows = q.limit(limit).all() if limit else q.all()
        return [r.id for r in rows]


# ---------------------------------------------------------------------------
def test_live_quiz_flow_end_to_end(client, app, adult_dob):
    register(client, adult_dob)

    run = client.post("/quiz/runs", json={"stance": "as_i_am"})
    assert run.status_code == 201
    body = run.get_json()
    assert body["stance"] == "as_i_am"
    assert body["tooltip"]  # stance explainer served as data
    assert "mental health professionals" in body["disclaimer"]

    answered = 0
    while answered < 10:
        nxt = client.get("/quiz/next-items", query_string={"stance": "as_i_am"})
        assert nxt.status_code == 200
        items = nxt.get_json()["items"]
        assert items, "engine ran out of items before dip-toes threshold"
        for item in items:
            resp = answer(client, item["id"], "as_i_am", 4)
            assert resp.status_code == 201, resp.get_json()
            answered += 1
            if answered >= 10:
                break

    prof = client.get("/quiz/profile", query_string={"stance": "as_i_am"})
    assert prof.status_code == 200
    data = prof.get_json()
    assert data["formed"] is True
    assert data["answers"] >= 10
    assert data["profile_version"] >= 1
    assert set(data["dimensions"]) == {
        "boldness", "warmth", "drive", "steadiness", "curiosity",
        "straightness", "heat", "humor", "community_focus", "cadence",
    }
    assert data["behavior_hints"]["boldness"]["band"] in {"low", "mid", "high"}


def test_scoring_matches_hand_computed_fixture(client, app, adult_dob):
    register(client, adult_dob)
    client.post("/quiz/runs", json={"stance": "as_i_am"})

    # Boldness: + item answered 5 -> keyed 5; - item answered 1 -> keyed 5.
    # mean keyed = 5 -> score (5-1)/4 = 1.0
    i1, _, _ = item_by_text(app, "Am the life of the party.")
    i2, _, _ = item_by_text(app, "Don't talk a lot.")
    assert answer(client, i1, "as_i_am", 5).status_code == 201
    assert answer(client, i2, "as_i_am", 1).status_code == 201

    # Warmth: + item answered 4 -> keyed 4; - item answered 4 -> keyed 2.
    # mean keyed = 3 -> score (3-1)/4 = 0.5
    i3, _, _ = item_by_text(app, "Am interested in people.")
    i4, _, _ = item_by_text(app, "Insult people.")
    assert answer(client, i3, "as_i_am", 4).status_code == 201
    assert answer(client, i4, "as_i_am", 4).status_code == 201

    prof = client.get("/quiz/profile", query_string={"stance": "as_i_am"}).get_json()
    assert prof["dimensions"]["boldness"]["score"] == pytest.approx(1.0)
    assert prof["dimensions"]["boldness"]["answers"] == 2
    assert prof["dimensions"]["warmth"]["score"] == pytest.approx(0.5)
    # confidence for n=2: 2/(2+3) = 0.4, no pairs answered in these dims
    assert prof["dimensions"]["boldness"]["confidence"] == pytest.approx(0.4)


def test_two_stances_separate_profiles_no_averaging(client, app, adult_dob):
    register(client, adult_dob)
    boldness_ids = items_of(app, "boldness")
    assert len(boldness_ids) >= 20

    for item_id in boldness_ids[:10]:
        assert answer_max(client, app, item_id, "as_i_am").status_code == 201
    for item_id in boldness_ids[10:20]:
        assert answer_min(client, app, item_id, "want_to_be_seen").status_code == 201

    a = client.get("/quiz/profile", query_string={"stance": "as_i_am"}).get_json()
    b = client.get("/quiz/profile", query_string={"stance": "want_to_be_seen"}).get_json()
    assert a["dimensions"]["boldness"]["score"] == pytest.approx(1.0)
    assert b["dimensions"]["boldness"]["score"] == pytest.approx(0.0)
    # No averaging: neither profile sits at the blend (0.5).
    assert a["profile_version"] >= 1 and b["profile_version"] >= 1

    with app.app_context():
        profiles = PersonaProfile.query.all()
        stances = {(p.stance, p.version) for p in profiles}
        assert ("as_i_am", 1) in stances and ("want_to_be_seen", 1) in stances
        by_stance = {p.stance: p for p in profiles if p.version == 1}
        a_scores = {s.dimension: s.score for s in by_stance["as_i_am"].scores}
        b_scores = {s.dimension: s.score for s in by_stance["want_to_be_seen"].scores}
        assert a_scores["boldness"] == pytest.approx(1.0)
        assert b_scores["boldness"] == pytest.approx(0.0)


def test_answered_items_never_reserved_and_pairs_spaced(client, app, adult_dob):
    register(client, adult_dob)
    client.post("/quiz/runs", json={"stance": "as_i_am"})

    with app.app_context():
        pair_of = {i.id: i.pair_group for i in QuizItem.query.filter(
            QuizItem.pair_group.isnot(None)).all()}

    served_batches = []
    for _ in range(8):
        nxt = client.get("/quiz/next-items", query_string={"stance": "as_i_am"})
        items = nxt.get_json()["items"]
        assert items
        served_batches.append([i["id"] for i in items])
        for item in items:
            assert answer(client, item["id"], "as_i_am", 3).status_code == 201

    flat = [i for batch in served_batches for i in batch]
    assert len(flat) == len(set(flat)), "an item was served twice"

    # Consistency partners: never in the same batch, never in adjacent ones.
    for idx, batch in enumerate(served_batches):
        groups = {pair_of[i] for i in batch if i in pair_of}
        assert len(groups) == len([i for i in batch if i in pair_of]), \
            "pair partners shared a batch"
        if idx + 1 < len(served_batches):
            next_groups = {pair_of[i] for i in served_batches[idx + 1] if i in pair_of}
            assert not (groups & next_groups), "pair partners in adjacent batches"


def test_dip_toes_profile_forms_at_threshold(client, app, adult_dob):
    register(client, adult_dob)
    ids = items_of(app, "boldness", limit=6) + items_of(app, "warmth", limit=5)
    assert len(ids) == 11

    for item_id in ids[:9]:
        assert answer(client, item_id, "as_i_am", 4).status_code == 201
    prof = client.get("/quiz/profile", query_string={"stance": "as_i_am"}).get_json()
    assert prof["formed"] is False
    assert prof["profile_version"] is None
    with app.app_context():
        assert PersonaProfile.query.count() == 0

    resp = answer(client, ids[9], "as_i_am", 4)
    assert resp.get_json()["profile_formed"] is True
    assert resp.get_json()["profile_version"] == 1

    resp = answer(client, ids[10], "as_i_am", 4)
    assert resp.get_json()["profile_version"] == 2, \
        "every answer after formation writes a new version"
    with app.app_context():
        versions = [p.version for p in PersonaProfile.query.order_by(PersonaProfile.version)]
        assert versions == [1, 2]
        v1 = PersonaProfile.query.filter_by(version=1).first()
        assert v1.behavior_hints, "§3.2 behavior hints stored on the version"


def test_duplicate_answer_rejected(client, app, adult_dob):
    register(client, adult_dob)
    item_id, _, _ = item_by_text(app, "Am always prepared.")
    assert answer(client, item_id, "as_i_am", 5).status_code == 201
    # Same item again — even under another stance — is a duplicate:
    # answers are per-user permanent.
    dup = answer(client, item_id, "as_i_was", 2)
    assert dup.status_code == 409
    with app.app_context():
        assert QuizAnswer.query.count() == 1


def test_inconsistent_pair_lowers_confidence(client, app, adult_dob, teen_dob):
    pair_plus, _, _ = item_by_text(app, "I start conversations with people I have just met.")
    pair_minus, _, _ = item_by_text(app, "Meeting new people, I usually hang back until they come to me.")
    others = [i for i in items_of(app, "boldness", limit=4)
              if i not in (pair_plus, pair_minus)][:2]

    def run_user(email, minus_response):
        c = client
        # fresh login per user: register switches the session
        register(c, adult_dob, email=email)
        c.post("/quiz/runs", json={"stance": "as_i_am"})
        assert answer(c, pair_plus, "as_i_am", 5).status_code == 201
        assert answer(c, pair_minus, "as_i_am", minus_response).status_code == 201
        for item_id in others:
            assert answer(c, item_id, "as_i_am", 3).status_code == 201
        prof = c.get("/quiz/profile", query_string={"stance": "as_i_am"}).get_json()
        return prof["dimensions"]["boldness"]["confidence"]

    # Consistent: + item 5 (keyed 5), - item 1 (keyed 5) -> agreement 1.0
    consistent = run_user("consistent@example.com", minus_response=1)
    # Inconsistent: + item 5 (keyed 5), - item 5 (keyed 1) -> agreement 0.0
    inconsistent = run_user("inconsistent@example.com", minus_response=5)

    assert inconsistent < consistent
    # Consistent keeps the full count-based confidence: n=4 -> 4/7.
    # (API rounds confidence to 4 decimals; tolerance matches.)
    assert consistent == pytest.approx(4 / 7, abs=1e-3)
    # Inconsistent is discounted to the pair floor: 4/7 * 0.4.
    assert inconsistent == pytest.approx(4 / 7 * 0.4, abs=1e-3)


def test_under16_cannot_start_run(client, app):
    dob = date.today().replace(year=date.today().year - 14)
    with app.app_context():
        db.session.add(User(
            email="kid@example.com",
            password_hash=generate_password_hash("password123"),
            date_of_birth=dob, teen_tier=False,
        ))
        db.session.commit()
    login = client.post("/auth/login", json={
        "email": "kid@example.com", "password": "password123"})
    assert login.status_code == 200
    run = client.post("/quiz/runs", json={"stance": "as_i_am"})
    assert run.status_code == 403


def test_start_run_auth_stance_validation_and_copy(client, app, adult_dob):
    assert client.post("/quiz/runs", json={"stance": "as_i_am"}).status_code == 401
    register(client, adult_dob)
    assert client.post("/quiz/runs", json={"stance": "sideways"}).status_code == 400
    for stance in ("as_i_am", "as_i_was", "want_to_be_seen", "should_be_seen"):
        body = client.post("/quiz/runs", json={"stance": stance}).get_json()
        assert body["tooltip"], stance
        # The banned word must not appear as a word in user-facing copy.
        for field in ("tooltip", "intro", "disclaimer", "note"):
            assert not re.search(r"\btest\b", body[field].lower()), (stance, field)


def test_bank_shape_and_seed_idempotent(app):
    from app.quiz.seed import seed_quiz_items
    with app.app_context():
        assert seed_quiz_items() == 0, "seed must be idempotent"
        assert QuizItem.query.count() == 367
        counts = {}
        for item in QuizItem.query.all():
            counts[item.dimension] = counts.get(item.dimension, 0) + 1
        assert counts == {
            "boldness": 30, "warmth": 30, "drive": 30, "steadiness": 30,
            "curiosity": 30, "straightness": 30, "heat": 47, "humor": 45,
            "community_focus": 50, "cadence": 45,
        }
        ipip = QuizItem.query.filter(QuizItem.source.like("IPIP%")).count()
        original = QuizItem.query.filter_by(source="original").count()
        assert ipip == 172 and original == 195
        # Every consistency pair: exactly two items, opposite keying.
        groups = {}
        for item in QuizItem.query.filter(QuizItem.pair_group.isnot(None)).all():
            groups.setdefault(item.pair_group, []).append(item.keyed_direction)
        assert len(groups) == 6
        for group, keys in groups.items():
            assert sorted(keys) == [-1, 1], group
        # Content rule + copy rule sweep over the whole bank.
        for item in QuizItem.query.all():
            assert not re.search(r"\btest\b", item.text.lower()), item.text
