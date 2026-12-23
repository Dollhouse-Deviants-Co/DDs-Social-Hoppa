"""Batch 1.5 — bank expansion checks (sociology first, psychology second).

The bank grew append-only from the Batch 1 seed of 147 to 367 items:
the four social dimensions were deepened with original items, the six
trait dimensions were brought to ~30 each from published IPIP keys, and
the Straightness items were swapped slot-for-slot for verbatim items
from the published preliminary IPIP scales for the HEXACO-PI
(Ashton, Lee & Goldberg, 2007 — ipip.ori.org/newHEXACO_PI_key.htm).
"""
import re

from app.extensions import db
from app.models import QuizItem
from app.quiz.items_data import ITEMS, SOCIAL_DIMENSIONS, TRAIT_DIMENSIONS
from app.quiz.seed import seed_quiz_items

BANNED = re.compile(
    r"\b(gun|guns|weapon|weapons|drug|drugs|violence|violent|kill|kills|"
    r"killed|knife|bomb|shoot|shooting|heroin|cocaine|meth)\b",
    re.IGNORECASE,
)


def _all_items(app):
    with app.app_context():
        return QuizItem.query.all()


def test_dimension_targets(app):
    counts = {}
    for item in _all_items(app):
        counts[item.dimension] = counts.get(item.dimension, 0) + 1
    # Psychology second: every trait dimension at ~30.
    for dim in TRAIT_DIMENSIONS:
        assert counts[dim] == 30, (dim, counts[dim])
    # Sociology first: every social dimension deep in the 40-60 band.
    for dim in SOCIAL_DIMENSIONS:
        assert 40 <= counts[dim] <= 60, (dim, counts[dim])
    assert sum(counts.values()) == 367


def test_every_item_has_provenance_keying_and_rank(app):
    for item in _all_items(app):
        assert item.source, item.text_key
        assert item.keyed_direction in (1, -1), item.text_key
        assert item.information_rank is not None, item.text_key
        assert item.information_rank > 0, item.text_key
        assert item.facet, item.text_key


def test_straightness_is_verbatim_hexaco(app):
    """The swap: no modeled 'proxy' items remain in Straightness; every
    item carries the real published source, and known verbatim items
    from the published key are present word-for-word."""
    with app.app_context():
        rows = QuizItem.query.filter_by(dimension="straightness").all()
        assert len(rows) == 30
        for row in rows:
            assert "HEXACO" in row.source, row.text
            assert "proxy" not in row.source.lower(), row.text
        texts = {row.text for row in rows}
        # Verbatim from ipip.ori.org/newHEXACO_PI_key.htm (fetched and
        # checked against the published key, Dec 23, 2026).
        assert "Don't pretend to be more than I am." in texts
        assert "Would never take things that aren't mine." in texts
        assert "Return extra change when a cashier makes a mistake." in texts
        assert "Don't think that I'm better than other people." in texts


def test_banned_content_sweep(app):
    for item in _all_items(app):
        assert not BANNED.search(item.text), item.text
        # The copy rule: it is a quiz, never the other word.
        assert not re.search(r"\btest\b", item.text.lower()), item.text


def test_no_duplicate_item_text(app):
    seen = {}
    for item in _all_items(app):
        norm = re.sub(r"\s+", " ", item.text.strip().lower())
        assert norm not in seen, (item.text, seen.get(norm))
        seen[norm] = item.text_key


def test_reseed_idempotent_same_count(app):
    with app.app_context():
        before = QuizItem.query.count()
        assert seed_quiz_items() == 0
        assert seed_quiz_items() == 0
        assert QuizItem.query.count() == before


def test_data_file_matches_seed_shape():
    """The data module itself: targets hold before the DB is involved,
    and tuple shape is uniform."""
    for dim in TRAIT_DIMENSIONS:
        assert len(ITEMS[dim]) == 30, dim
    for dim in SOCIAL_DIMENSIONS:
        assert 40 <= len(ITEMS[dim]) <= 60, dim
    for dim, items in ITEMS.items():
        for entry in items:
            assert len(entry) == 7, (dim, entry)


def test_engine_serves_new_social_items(client, app, adult_dob):
    """Answer the whole Batch 1 heat set directly; the engine must then
    serve Batch 1.5 heat items (text_key beyond the original 9)."""
    resp = client.post("/auth/register", json={
        "email": "expansion@example.com", "password": "password123",
        "date_of_birth": adult_dob, "terms_accepted": True,
    })
    assert resp.status_code == 201, resp.get_json()
    assert client.post("/quiz/runs", json={"stance": "as_i_am"}).status_code == 201

    with app.app_context():
        originals = (QuizItem.query.filter_by(dimension="heat")
                     .order_by(QuizItem.text_key).limit(9).all())
        original_ids = [i.id for i in originals]
        assert all(i.text_key <= "quiz.item.heat.009" for i in originals)

    for item_id in original_ids:
        r = client.post("/quiz/answers", json={
            "item_id": item_id, "stance": "as_i_am", "response": 3})
        assert r.status_code == 201, r.get_json()

    nxt = client.get("/quiz/next-items",
                     query_string={"stance": "as_i_am", "count": 10})
    assert nxt.status_code == 200
    served = nxt.get_json()["items"]
    new_heat = [i for i in served
                if i["dimension"] == "heat"
                and i["text_key"] > "quiz.item.heat.009"]
    assert new_heat, f"no Batch 1.5 heat item served: {served}"
