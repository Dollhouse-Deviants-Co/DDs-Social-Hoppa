"""Idempotent item-bank seeder.

Inserts any bank item whose text_key is not yet in quiz_items; never
updates or deletes existing rows, so re-running on every boot is safe
and live answer history is never disturbed. text_key format:
quiz.item.<dimension>.<NNN> — the same key the locale files use.
"""
from ..extensions import db
from ..models import QuizItem
from .items_data import ITEMS


def seed_quiz_items() -> int:
    """Insert missing bank items. Returns how many were inserted."""
    inserted = 0
    for dimension, items in ITEMS.items():
        existing = {
            row.text_key
            for row in QuizItem.query.filter_by(dimension=dimension).all()
        }
        for idx, (text, keyed, style, phrasing, facet, source, pair_group) in enumerate(items):
            text_key = f"quiz.item.{dimension}.{idx + 1:03d}"
            if text_key in existing:
                continue
            db.session.add(QuizItem(
                text_key=text_key,
                text=text,
                dimension=dimension,
                facet=facet,
                # Highest-information items are listed first in the bank.
                # The floor keeps ranks positive however deep a dimension
                # grows; it does not change any rank the old formula gave
                # (the deepest pre-expansion list ended at 0.62).
                information_rank=max(round(1.0 - idx * 0.02, 4), 0.02),
                style=style,
                source=source,
                keyed_direction=keyed,
                phrasing=phrasing,
                pair_group=pair_group,
                active=True,
            ))
            inserted += 1
    if inserted:
        db.session.commit()
    return inserted
