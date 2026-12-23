"""Quiz copy served as data: stance explainers, intro, disclaimer.

Stances (PLAN.md §3.3, Higgins' self-discrepancy framing): the user picks
a stance BEFORE each run and answers through it. Each stance's run is its
own persona profile — never averaged with another stance. The explainer
tooltip for each stance ships with the start-run response so every client
shows the same words. Canonical English strings live in the en locale
file under these keys; this module holds the key map + the fallback text.
"""

STANCES = ("as_i_am", "as_i_was", "want_to_be_seen", "should_be_seen")

STANCE_COPY = {
    "as_i_am": {
        "label": "As I am",
        "tooltip": (
            "Answer as the person you are right now, day to day. "
            "Jax built from this stance sounds like the real, current you."
        ),
    },
    "as_i_was": {
        "label": "As I was",
        "tooltip": (
            "Answer as the person you used to be — an earlier chapter of you. "
            "Jax built from this stance performs that earlier self."
        ),
    },
    "want_to_be_seen": {
        "label": "As I want to be seen",
        "tooltip": (
            "Answer as the person you would love people to meet online — "
            "your hopes and wishes for your presence. Jax built from this "
            "stance performs that self."
        ),
    },
    "should_be_seen": {
        "label": "As I should be seen",
        "tooltip": (
            "Answer as the person you feel you ought to be — the duties and "
            "promises you hold yourself to. Jax built from this stance "
            "performs that self."
        ),
    },
}

INTRO = (
    "This is a quiz, and it shapes Jax — your social presence. There is no "
    "set number of questions and no finish line: answer a handful and Jax "
    "already has a working read on you; answer more whenever you like and "
    "Jax gets sharper. Nothing here locks you out of anything, and you can "
    "reshape Jax whenever you want."
)

DISCLAIMER = (
    "This quiz is based on and inspired by well-known personality tools "
    "and personality research. It exists to shape how Jax shows up for "
    "you. It is not a medical or mental-health tool, it makes no claims "
    "about your health, and it is never a substitute for medical or "
    "mental health professionals."
)

CONFIDENCE_LABELS = (
    (0.34, "Getting a feel"),
    (0.67, "Good read"),
    (1.01, "Sharp read"),
)


def confidence_label(confidence: float) -> str:
    for ceiling, label in CONFIDENCE_LABELS:
        if confidence < ceiling:
            return label
    return CONFIDENCE_LABELS[-1][1]
