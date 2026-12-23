"""Quiz scoring — v1 ranked-order additive scoring + stored confidence.

PLAN.md §8: NOT full IRT/CAT. Each dimension's score is the mean of its
keyed answer values under one stance, normalized to 0.0–1.0:

    keyed value  = response            (item keyed +1)
                 = 6 - response        (item keyed -1, reverse-keyed)
    score        = (mean of keyed values - 1) / 4

Confidence is the honest replacement for a progress bar (PLAN.md §2):
it grows with answer count per dimension and is DISCOUNTED by
consistency-pair disagreement — a pair of near-duplicate items answered
incompatibly lowers confidence in that dimension. It never accuses the
user of anything; it only widens Jax's uncertainty.
"""
from ..models import QuizAnswer, QuizItem
from .items_data import DIMENSIONS

# A working persona profile forms from this many answers under one stance
# (PLAN.md hard rule: dip-your-toes, ~10 answers, no lock-in gate).
PROFILE_FORM_THRESHOLD = 10

# Confidence growth: n answers -> n / (n + K). 2 answers ≈ 0.40 (a theme),
# 10 ≈ 0.77, 20 ≈ 0.87 — honest about how coarse a short read is (§1.1).
_CONFIDENCE_K = 3.0
# A fully contradictory consistency pair keeps this fraction of the
# count-based confidence; full agreement keeps all of it.
_PAIR_FLOOR = 0.4


def keyed_value(item: QuizItem, response: int) -> int:
    return response if item.keyed_direction >= 0 else 6 - response


def _answers_for(user_id: int, stance: str):
    return (
        QuizAnswer.query.filter_by(user_id=user_id, stance=stance)
        .join(QuizItem, QuizAnswer.item_id == QuizItem.id)
        .all()
    )


def compute_scores(user_id: int, stance: str) -> dict:
    """Per-dimension {score, confidence, answers} from one stance's answers.

    Answers are per-user permanent and tagged with the stance of the run
    that produced them; scores are computed per stance and never blended
    across stances (stance-as-lens, PLAN.md §3.3).
    """
    answers = _answers_for(user_id, stance)
    items = {item.id: item for item in QuizItem.query.all()}

    keyed_by_dim = {dim: [] for dim in DIMENSIONS}
    pair_keyed = {}  # pair_group -> {item_id: keyed value}
    pair_dim = {}
    for ans in answers:
        item = items.get(ans.item_id)
        if item is None:
            continue
        try:
            response = int(ans.response)
        except (TypeError, ValueError):
            continue
        kv = keyed_value(item, response)
        keyed_by_dim[item.dimension].append(kv)
        if item.pair_group:
            pair_keyed.setdefault(item.pair_group, {})[item.id] = kv
            pair_dim[item.pair_group] = item.dimension

    # Consistency-pair agreement per dimension (only pairs fully answered
    # under this stance count).
    agreements_by_dim = {dim: [] for dim in DIMENSIONS}
    for group, by_item in pair_keyed.items():
        if len(by_item) == 2:
            a, b = by_item.values()
            agreements_by_dim[pair_dim[group]].append(1.0 - abs(a - b) / 4.0)

    result = {}
    for dim in DIMENSIONS:
        values = keyed_by_dim[dim]
        n = len(values)
        if n == 0:
            result[dim] = {"score": None, "confidence": 0.0, "answers": 0}
            continue
        score = (sum(values) / n - 1.0) / 4.0
        confidence = n / (n + _CONFIDENCE_K)
        agreements = agreements_by_dim[dim]
        if agreements:
            mean_agreement = sum(agreements) / len(agreements)
            confidence *= _PAIR_FLOOR + (1.0 - _PAIR_FLOOR) * mean_agreement
        result[dim] = {
            "score": round(score, 4),
            "confidence": round(confidence, 4),
            "answers": n,
        }
    return result


def stance_answer_count(user_id: int, stance: str) -> int:
    return QuizAnswer.query.filter_by(user_id=user_id, stance=stance).count()


def humor_style(user_id: int, stance: str):
    """Dominant humor facet (dry / playful / sarcastic / wholesome) from
    facet means over answered humor items, or None if none answered."""
    answers = _answers_for(user_id, stance)
    items = {item.id: item for item in QuizItem.query.all()}
    facet_values = {}
    for ans in answers:
        item = items.get(ans.item_id)
        if item is None or item.dimension != "humor" or not item.facet:
            continue
        try:
            response = int(ans.response)
        except (TypeError, ValueError):
            continue
        facet_values.setdefault(item.facet, []).append(keyed_value(item, response))
    if not facet_values:
        return None
    return max(facet_values, key=lambda f: sum(facet_values[f]) / len(facet_values[f]))


def _band(score):
    if score is None:
        return "unknown"
    if score >= 0.6:
        return "high"
    if score <= 0.4:
        return "low"
    return "mid"


# PLAN.md §3.2, dimension -> behavior mapping, as data. Each entry:
# dimension -> band -> (voice, comment_style, heat_map, presentation).
# Batch 2 renders these; Batch 1 stores them on every persona version.
_BEHAVIOR = {
    "boldness": {
        "high": ("Shorter, declarative sentences; fewer hedges.",
                 "Suggests leading replies, quote-posts, and starting threads.",
                 "Weights breaking and widely-shared items higher.",
                 "Confident idle poses, direct gaze."),
        "low": ("More measured phrasing; more hedges.",
                "Suggests replies over starting threads.",
                "Weights steady community items over breaking ones.",
                "Relaxed idle poses."),
        "mid": ("Balanced sentence length and hedging.",
                "Mix of replies and thread-starters.",
                "Balanced breaking/community weighting.",
                "Neutral idle poses."),
    },
    "warmth": {
        "high": ("More affirmations; names people; thanks often.",
                 "Supportive replies first; de-escalation drafts when threads turn hostile.",
                 "Weights friends' and community posts over strangers'.",
                 "Softer color accents in outfit variants."),
        "low": ("Neutral tone; fewer affirmations.",
                "Informational replies first.",
                "Weights topic relevance over relationship.",
                "Standard outfit accents."),
        "mid": ("Warm but even tone.",
                "Supportive and informational replies in balance.",
                "Balanced relationship/topic weighting.",
                "Standard outfit accents."),
    },
    "drive": {
        "high": ("Structured, list-friendly drafts.",
                 "Suggests scheduled series, follow-ups, and part-twos.",
                 "Weights planning and calendar surfaces; consistency streaks.",
                 None),
        "low": ("Loose, freeform drafts.",
                "One-off suggestions over series.",
                "Weights in-the-moment surfaces.",
                None),
        "mid": ("Lightly structured drafts.",
                "Occasional series suggestions.",
                "Balanced planning/moment weighting.",
                None),
    },
    "steadiness": {
        "high": ("Even tone under provocation.",
                 "Offers cooling-off drafts for heated replies.",
                 "Down-weights outrage bait.",
                 "Calm idle animation."),
        "low": ("Reactive, expressive tone.",
                "In-the-moment reply drafts.",
                "Standard weighting on heated topics.",
                "Animated idle."),
        "mid": ("Mostly even tone.",
                "Standard reply drafts.",
                "Standard weighting.",
                "Standard idle animation."),
    },
    "curiosity": {
        "high": ("More questions, references, and tangents.",
                 "Surfaces weird and niche angles to comment on.",
                 "Widens the topic radius beyond core interests.",
                 "Shimmer accent effects unlocked."),
        "low": ("Straightforward, on-topic voice.",
                "Mainstream angles first.",
                "Stays inside core interests.",
                "Standard effects."),
        "mid": ("Occasional questions and tangents.",
                "Mix of familiar and niche angles.",
                "Slightly widened topic radius.",
                "Standard effects."),
    },
    "straightness": {
        "high": ("No flattery, no exaggeration.",
                 "Blocks sycophantic or misleading draft patterns; credits sources.",
                 "Down-weights rage-farming and engagement bait.",
                 None),
        "low": ("Warmer framing, more polish.",
                "Softer draft patterns allowed.",
                "Standard weighting.",
                None),
        "mid": ("Plain framing without polish or bluntness.",
                "Standard draft patterns; credits sources on request.",
                "Standard weighting.",
                None),
    },
    "heat": {
        "high": ("Spicier word choices, within the user's own limits.",
                 "Hotter takes offered — always as drafts the user approves.",
                 "Weights controversy and contested topics.",
                 "Edgier outfit variants."),
        "low": ("Mild word choices.",
                "Measured takes offered as drafts.",
                "Down-weights controversy.",
                "Softer outfit variants."),
        "mid": ("Moderate word choices.",
                "Balanced takes offered as drafts.",
                "Standard controversy weighting.",
                "Standard outfit variants."),
    },
    "humor": {
        "high": ("Joke format defaults match the user's humor style.",
                 "Meme and reaction suggestions match the humor style.",
                 "Weights humorous content in the chosen style.",
                 "Expression set matches the humor style."),
        "low": ("Humor used sparingly.",
                "Few meme or reaction suggestions.",
                "Standard weighting on humorous content.",
                "Restrained expression set."),
        "mid": ("Humor in balance with serious replies.",
                "Occasional meme and reaction suggestions.",
                "Standard weighting on humorous content.",
                "Standard expression set."),
    },
    "community_focus": {
        "high": ("'We / this community' framing.",
                 "Proposes more boosts and replies than original posts.",
                 "Community content surfaced first.",
                 None),
        "low": ("'I / my' framing.",
                "Proposes original posts first.",
                "Own content and close circle surfaced first.",
                None),
        "mid": ("Balanced 'I' and 'we' framing.",
                "Even mix of original posts, boosts, and replies.",
                "Balanced surfacing.",
                None),
    },
    "cadence": {
        "high": (None,
                 "Instant-reply suggestions.",
                 "Frequent refresh and alert frequency.",
                 None),
        "low": (None,
                "Batching suggestions over instant replies.",
                "Digest-style refresh and alert frequency.",
                None),
        "mid": (None,
                "Mix of instant and batched suggestions.",
                "Standard refresh and alert frequency.",
                None),
    },
}


def behavior_hints(scores: dict, humor: str = None) -> dict:
    """PLAN.md §3.2 mapping, computed from a scores dict (data level)."""
    hints = {}
    for dim, entry in scores.items():
        band = _band(entry["score"])
        table = _BEHAVIOR.get(dim, {})
        voice, comment_style, heat_map, presentation = table.get(
            band, table.get("mid", (None, None, None, None)))
        hints[dim] = {
            "band": band,
            "voice": voice,
            "comment_style": comment_style,
            "heat_map": heat_map,
            "presentation": presentation,
        }
    if humor:
        hints["humor_style"] = humor
    return hints
