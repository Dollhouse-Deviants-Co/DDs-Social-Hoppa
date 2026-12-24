"""Persona profile formation — versioned, per stance, never blended.

A new PersonaProfile row is written when a stance's profile first forms
(>= PROFILE_FORM_THRESHOLD answers under that stance) and again on every
subsequent answer under that stance. Old versions are never mutated and
never deleted: restart/history rules live in PLAN.md §2.5, and persona
data stays structurally separate from account content (posts).
"""
from ..extensions import db
from ..models import DimensionScore, PersonaProfile, User
from .scoring import PROFILE_FORM_THRESHOLD, behavior_hints, compute_scores, humor_style, stance_answer_count


def form_persona_version(user_id: int, stance: str):
    """Write a new persona version for (user, stance) if the stance's
    profile has formed. Returns the new PersonaProfile, or None."""
    if stance_answer_count(user_id, stance) < PROFILE_FORM_THRESHOLD:
        return None

    scores = compute_scores(user_id, stance)
    last = (
        PersonaProfile.query.filter_by(user_id=user_id, stance=stance)
        .order_by(PersonaProfile.version.desc())
        .first()
    )
    version = (last.version + 1) if last else 1

    user = db.session.get(User, user_id)
    profile = PersonaProfile(
        user_id=user_id,
        stance=stance,
        version=version,
        is_active_presentation=True,
        archived=False,
        # Presentation is the user's standing choice, copied in — the
        # quiz never infers it (PLAN.md §4).
        presentation=user.jax_presentation if user else None,
        behavior_hints=behavior_hints(scores, humor_style(user_id, stance)),
    )
    db.session.add(profile)
    db.session.flush()

    for dim, entry in scores.items():
        if entry["answers"] == 0:
            continue
        db.session.add(DimensionScore(
            profile_id=profile.id,
            dimension=dim,
            score=entry["score"],
            confidence=entry["confidence"],
        ))

    # The newest formed profile is the active presentation by default
    # (PLAN.md §3.3); the user can designate another one later.
    PersonaProfile.query.filter(
        PersonaProfile.user_id == user_id,
        PersonaProfile.id != profile.id,
    ).update({"is_active_presentation": False})

    db.session.commit()
    return profile
