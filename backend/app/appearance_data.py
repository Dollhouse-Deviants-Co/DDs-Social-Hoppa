"""Jax fur appearance — the grounded real-coat lists (Batch 2 follow-on).

Sonja's ruling (VISION-FIRSTRUN.md addendum, Dec 23, 2026): Jax is a
bunny ON PURPOSE — non-human, so the app racially excludes nobody — and
fur color / pattern / markings / eye color are a detailed USER CHOICE
in the base build, so a user can portray THEMSELVES in their bunny
(albino white with red eyes; white splotches across the face; whatever
is theirs). The choices are grounded in REAL rabbit coats, researched
Dec 23, 2026 — no fantasy colors:

Base colors and pattern groups follow the American Rabbit Breeders
Association (ARBA) Standard of Perfection color groups — Agouti
(chestnut, chinchilla, opal, lynx), Self (black, blue, chocolate,
lilac, ruby-eyed white, blue-eyed white), Shaded (siamese sable, seal,
smoke pearl, tortoiseshell, sable point), Wide Band (red, orange,
fawn, cream), Pointed White (Himalayan-type), Tan Pattern (otter /
marten), Ticked (steel, silvered Argente), Broken (any color + white).
Markings cover the real named ones: Dutch (white blaze, saddle band,
white feet), Broken's butterfly nose marking and face splotches, and
Vienna markings (white blaze/snip and feet, the blue-eye carrier look).
Eye colors are the documented rabbit set: brown (most common), amber,
blue, blue-grey (dilute-linked), ruby red and pink (albino / pigment-
dilute), and marbled (sectoral heterochromia). Each eye is also
choosable independently (eye_color_left / eye_color_right):
heterochromia — two different colored eyes — happens in nature, in
bunnies and in people; rare, but real, and nobody gets left out
(Sonja, Dec 23, 2026). eye_color stays as the matched-pair
convenience: setting it sets both eyes.

Appearance is USER-CHOSEN ONLY — never inferred from quiz scores,
identity, or anything else — and combinations are never forced: the
user may pair any base with any eyes. The albino base reads naturally
with ruby or pink eyes, but the choice stays theirs.

The same module carries Jax's BODY & DEVICES choices (Add run 2):
ears, mobility aids, limb difference, fixed arm position, vision
presentation, per-side hearing devices, and opt-in Down syndrome
features — first-class representation choices, never afterthoughts,
because the avatar has to be able to represent the user.
"""

# (slug, plain label) — labels are served to the frontend as data.
FUR_BASES = (
    ("black", "Black"),
    ("chocolate", "Chocolate"),
    ("blue", "Blue"),
    ("lilac", "Lilac"),
    ("chestnut-agouti", "Chestnut agouti"),
    ("chinchilla", "Chinchilla"),
    ("opal", "Opal (blue agouti)"),
    ("lynx", "Lynx (lilac agouti)"),
    ("red", "Red"),
    ("orange", "Orange"),
    ("fawn", "Fawn"),
    ("cream", "Cream"),
    ("sable", "Siamese sable"),
    ("seal", "Seal"),
    ("smoke-pearl", "Smoke pearl"),
    ("tortoiseshell", "Tortoiseshell"),
    ("sable-point", "Sable point"),
    ("white-rew", "White — ruby-eyed (albino)"),
    ("white-bew", "White — blue-eyed"),
)

FUR_PATTERNS = (
    ("self", "Self (solid, one color)"),
    ("broken", "Broken (color patches on white)"),
    ("dutch", "Dutch markings"),
    ("pointed-white", "Pointed white (Himalayan points)"),
    ("tan-pattern", "Tan pattern (otter / marten)"),
    ("silvered", "Silvered"),
    ("ticked-steel", "Ticked (steel)"),
    ("harlequin", "Harlequin patches"),
)

MARKINGS = (
    ("none", "No extra markings"),
    ("face-splotches", "White splotches across the face"),
    ("blaze", "White blaze up the face"),
    ("vienna", "Vienna markings (blaze and white feet)"),
    ("butterfly", "Butterfly nose marking"),
    ("eye-circles", "Light eye circles"),
    ("white-feet", "White feet"),
    ("saddle-band", "White saddle band"),
)

EYE_COLORS = (
    ("brown", "Brown"),
    ("amber", "Amber"),
    ("blue", "Blue"),
    ("blue-grey", "Blue-grey"),
    ("red", "Ruby red"),
    ("pink", "Pink"),
    ("marbled", "Marbled"),
)

# Field name -> (options, default). The default is only a starting
# point on the most ordinary real coat; the user changes it freely.
APPEARANCE_FIELDS = {
    "fur_base": (FUR_BASES, "black"),
    "fur_pattern": (FUR_PATTERNS, "self"),
    "markings": (MARKINGS, "none"),
    "eye_color": (EYE_COLORS, "brown"),
}


def _enum_fields():
    """All slug-validated fields: the fur fields plus the body fields."""
    return {**APPEARANCE_FIELDS, **BODY_FIELDS}


def appearance_options():
    """{field: [{"value": slug, "label": label}, ...]} for the UI.
    Enum fields only — the boolean opt-ins are plain true/false, and
    the extra-devices list rides along under its own key. An option
    may carry a "help" note (OPTION_HELP) — plain copy, never a
    restriction."""
    served = {}
    for field, (options, _default) in _enum_fields().items():
        served[field] = [
            {
                "value": slug,
                "label": label,
                **({"help": OPTION_HELP[(field, slug)]}
                   if (field, slug) in OPTION_HELP else {}),
            }
            for slug, label in options
        ]
    served[EXTRA_DEVICES_FIELD] = [
        {"value": slug, "label": label} for slug, label in EXTRA_DEVICES
    ]
    return served


def appearance_defaults():
    defaults = {
        field: default
        for field, (_options, default) in _enum_fields().items()
    }
    defaults.update(BOOLEAN_FIELDS)
    defaults[EXTRA_DEVICES_FIELD] = []
    return defaults


def is_valid(field, value):
    options, _default = _enum_fields()[field]
    return value in {slug for slug, _label in options}


# Independent per-eye fields. Both validate against EYE_COLORS; the
# plain `eye_color` field above is the matched-pair convenience.
EYE_SIDE_FIELDS = ("eye_color_left", "eye_color_right")


def is_valid_eye(value):
    return value in {slug for slug, _label in EYE_COLORS}


# ---------------------------------------------------------------------------
# Body & devices (Add run 2, Sonja Dec 23, 2026): ears, mobility aids,
# limb difference, fixed arm position, vision presentation, hearing
# devices per side, and Down syndrome features. Sonja's governing
# principle: you are picking an avatar to represent YOURSELF — if those
# choices aren't there, it isn't representing you. Impairments and
# assistive devices are first-class choices, never afterthoughts, and
# like everything else here they are USER-CHOSEN ONLY, never inferred.
# How blindness SHOWS (closed eyes / sunglasses / bandana) is the
# user's own call. Hearing devices are independent per side, the same
# shape as the heterochromia eyes.
# ---------------------------------------------------------------------------

EARS = (
    ("upright", "Upright ears"),
    ("lop", "Lop ears (folded over)"),
    ("half_lop", "Half-lop ears (one up, one folded)"),
    ("short_pointy", "Short, pointy ears"),
    ("round", "Round ears"),
)

MOBILITY_AIDS = (
    ("none", "No mobility aid"),
    ("manual_wheelchair", "Manual wheelchair"),
    ("power_wheelchair", "Power wheelchair"),
    ("power_wheelchair_sip_puff", "Power wheelchair (sip-and-puff control)"),
    ("cane", "Cane"),
    ("white_cane", "White cane"),
    ("walker", "Walker"),
    ("crutches", "Crutches"),
)

LIMB_DIFFERENCES = (
    ("none", "No limb difference"),
    ("arm_left", "Left arm difference"),
    ("arm_right", "Right arm difference"),
    ("arms_both", "Both arms difference"),
    ("leg_left", "Left leg difference"),
    ("leg_right", "Right leg difference"),
    ("legs_both", "Both legs difference"),
)

ARM_POSITIONS = (
    ("natural", "Arms move naturally"),
    ("fixed_left", "Left arm held in a fixed position"),
    ("fixed_right", "Right arm held in a fixed position"),
    ("fixed_both", "Both arms held in a fixed position"),
)

VISION_PRESENTATIONS = (
    ("sighted", "Sighted"),
    ("blind_closed_eyes", "Blind — closed eyes"),
    ("blind_sunglasses", "Blind — sunglasses"),
    ("blind_bandana", "Blind — bandana over the eyes"),
    ("low_vision", "Low vision"),
)

HEARING_DEVICES = (
    ("none", "No hearing device"),
    ("hearing_aid", "Hearing aid"),
    ("cochlear_implant", "Cochlear implant"),
)

# ---------------------------------------------------------------------------
# Corrective items, prosthetics & extra devices (Add run 3, Sonja
# Dec 23, 2026): the "boring" real stuff — dental braces and clear
# aligners, corrective glasses, prosthetics per limb, an assistance
# dog, communication aids, and a multi-select of further devices.
# Assistive devices are the money build; dress-up (clothing, jewelry,
# piercings, footwear) is a separate system, later. A limb can carry
# BOTH a limb difference AND a prosthetic — the prosthetic is how many
# people present — so the fields never cross-validate each other away.
# ---------------------------------------------------------------------------

DENTAL = (
    ("none", "No braces or aligners"),
    ("metal_braces_top", "Metal braces — top teeth"),
    ("metal_braces_bottom", "Metal braces — bottom teeth"),
    ("metal_braces_both", "Metal braces — top and bottom"),
    ("clear_aligners", "Clear aligners"),
)

# Plain-copy notes on individual options — information, never a
# restriction. Clear aligners aren't sold everywhere; metal braces
# are the option in some countries. Either way Jax wears what the
# user wears.
OPTION_HELP = {
    ("dental", "clear_aligners"):
        "Clear aligners aren't available in every country — metal "
        "braces are the option in some places. Whichever is yours, "
        "your Jax can wear it too.",
}

CORRECTIVE_EYEWEAR = (
    ("none", "No glasses"),
    ("glasses", "Glasses (corrective lenses)"),
)

# One shared option list for all four prosthetic fields: modern,
# respectful wording only ("prosthetic hand / arm / leg" in copy).
PROSTHETIC = (
    ("none", "No prosthetic"),
    ("prosthetic", "Prosthetic"),
)

COMMUNICATION_AIDS = (
    ("none", "No communication aid"),
    ("aac_tablet", "AAC tablet (communication device)"),
    ("communication_board", "Communication board"),
)

# Further devices, multi-select: the user ticks everything their Jax
# carries. Anything not listed here has a real home too — the
# representation request channel (POST /representation-requests).
EXTRA_DEVICES = (
    ("oxygen_cannula", "Oxygen cannula"),
    ("insulin_pump", "Insulin pump"),
    ("cgm_sensor", "CGM sensor (glucose monitor)"),
    ("feeding_tube", "Feeding tube"),
    ("tracheostomy", "Tracheostomy"),
    ("ostomy", "Ostomy"),
    ("afo_leg_braces", "AFO leg braces (ankle-foot orthoses)"),
    ("back_brace", "Back brace"),
)

EXTRA_DEVICES_FIELD = "extra_devices"
EXTRA_DEVICE_SLUGS = frozenset(slug for slug, _label in EXTRA_DEVICES)


def clean_extra_devices(value):
    """Validate + dedupe an extra_devices payload. Returns the cleaned
    list (first-seen order kept), or None when the value is not a list
    of known device slugs."""
    if not isinstance(value, list):
        return None
    cleaned = []
    for slug in value:
        if slug not in EXTRA_DEVICE_SLUGS:
            return None
        if slug not in cleaned:
            cleaned.append(slug)
    return cleaned


# ---------------------------------------------------------------------------
# Amputation LEVELS (Add run 4, Sonja Dec 23, 2026): amputation is
# specified by level, per limb — partial hand is not a hand, below the
# elbow is not at the shoulder, and the naming stays that specific
# everywhere it surfaces. The levels coexist with the coarse
# limb_difference field (kept as-is) and with the prosthetic fields:
# a level PLUS a prosthetic on the same limb is a normal presentation
# and is never cross-validated away. And per the SHOWCASE rule
# (VISION-FIRSTRUN.md, Add run 4): Jax is rendered full and visible —
# amputations and prosthetics are never cropped, turned away, or
# hidden by the app; hiding is only ever the user's own choice.
# ---------------------------------------------------------------------------

AMPUTATION_ARM = (
    ("none", "No amputation"),
    ("partial_hand", "Partial hand"),
    ("hand", "Hand"),
    ("partial_forearm", "Partial forearm"),
    ("below_elbow", "Below the elbow"),
    ("at_elbow", "At the elbow"),
    ("partial_upper_arm", "Partial upper arm"),
    ("above_elbow", "Above the elbow"),
    ("at_shoulder", "At the shoulder"),
)

AMPUTATION_LEG = (
    ("none", "No amputation"),
    ("partial_foot", "Partial foot"),
    ("foot", "Foot"),
    ("partial_shin", "Partial shin"),
    ("below_knee", "Below the knee"),
    ("at_knee", "At the knee"),
    ("partial_thigh", "Partial thigh"),
    ("above_knee", "Above the knee"),
    ("at_hip", "At the hip"),
)

AMPUTATION_FIELDS = (
    "amputation_arm_left", "amputation_arm_right",
    "amputation_leg_left", "amputation_leg_right",
)

# ---------------------------------------------------------------------------
# Stroke / one-sided weakness (Add run 5, Sonja Dec 23, 2026): a
# stroke can hit at almost any age, and the whole left or right side —
# face and body — can go limp and unusable. Hemiparesis names the
# side. The LIMP arm (totally relaxed, no tone) is its own pair of
# boolean fields, independent of the hemiparesis side and DISTINCT
# from arm_position's fixed/held states (MS/MD): limp and stuck are
# different bodies, and each gets its own honest option. FACIAL
# involvement is sensitive — it can be a sore subject — so its
# portrayal is the user's call ONLY: not_shown is the default, and
# subtle / shown exist for the user who wants their Jax to carry it.
# Never inferred, never imposed.
# ---------------------------------------------------------------------------

HEMIPARESIS = (
    ("none", "No one-sided weakness"),
    ("left", "Left side"),
    ("right", "Right side"),
)

FACIAL_DROOP = (
    ("not_shown", "Not shown"),
    ("subtle", "Subtle"),
    ("shown", "Shown"),
)

LIMP_ARM_FIELDS = ("arm_limp_left", "arm_limp_right")

# Body enum fields: field -> (options, default). The hearing fields
# share one option list and are independent per side; so do the four
# prosthetic fields (one per limb).
BODY_FIELDS = {
    "ears": (EARS, "upright"),
    "mobility_aid": (MOBILITY_AIDS, "none"),
    "limb_difference": (LIMB_DIFFERENCES, "none"),
    "arm_position": (ARM_POSITIONS, "natural"),
    "vision_presentation": (VISION_PRESENTATIONS, "sighted"),
    "hearing_left": (HEARING_DEVICES, "none"),
    "hearing_right": (HEARING_DEVICES, "none"),
    "dental": (DENTAL, "none"),
    "corrective_eyewear": (CORRECTIVE_EYEWEAR, "none"),
    "prosthetic_arm_left": (PROSTHETIC, "none"),
    "prosthetic_arm_right": (PROSTHETIC, "none"),
    "prosthetic_leg_left": (PROSTHETIC, "none"),
    "prosthetic_leg_right": (PROSTHETIC, "none"),
    "amputation_arm_left": (AMPUTATION_ARM, "none"),
    "amputation_arm_right": (AMPUTATION_ARM, "none"),
    "amputation_leg_left": (AMPUTATION_LEG, "none"),
    "amputation_leg_right": (AMPUTATION_LEG, "none"),
    "communication_aid": (COMMUNICATION_AIDS, "none"),
    "hemiparesis": (HEMIPARESIS, "none"),
    "facial_droop": (FACIAL_DROOP, "not_shown"),
}

HEARING_SIDE_FIELDS = ("hearing_left", "hearing_right")

PROSTHETIC_FIELDS = (
    "prosthetic_arm_left", "prosthetic_arm_right",
    "prosthetic_leg_left", "prosthetic_leg_right",
)

# Boolean opt-ins: field -> default. Down syndrome features are a
# presentation the user may choose for their Jax — opt-in only. An
# assistance dog works alongside its person; also opt-in only. The
# limp arms (Add run 5) are plain true/false too: a totally relaxed
# arm, per side, independent of the hemiparesis side.
BOOLEAN_FIELDS = {
    "down_syndrome_features": False,
    "assistance_dog": False,
    "arm_limp_left": False,
    "arm_limp_right": False,
}

# Every key PUT /persona/appearance accepts.
ALL_APPEARANCE_FIELDS = (
    tuple(APPEARANCE_FIELDS)
    + EYE_SIDE_FIELDS
    + tuple(BODY_FIELDS)
    + tuple(BOOLEAN_FIELDS)
    + (EXTRA_DEVICES_FIELD,)
)
