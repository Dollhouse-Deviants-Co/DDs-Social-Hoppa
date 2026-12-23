"""The Batch 1 item bank for the Jax quiz.

Provenance, recorded per item in the `source` field:
- Trait core: International Personality Item Pool (IPIP), ipip.ori.org —
  public domain, placed there by the Oregon Research Institute; may be used,
  copied and adapted for any purpose without permission. Big Five domain
  items are the canonical IPIP-50 factor markers (Goldberg, 1992) plus
  IPIP-NEO / IPIP pool facet items, mapped onto Jax's dimension names:
  Boldness <- Extraversion, Warmth <- Agreeableness, Drive <-
  Conscientiousness, Steadiness <- Emotional Stability, Curiosity <-
  Intellect/Openness, Straightness <- the IPIP pool's Honesty-Humility
  proxy scales (Sincerity / Fairness / Modesty facets).
- Social-presentation items (Heat, Humor, Self<->Community, Cadence) and
  the consistency pairs are ORIGINAL, written for Jax following the
  behavior-first playbook in PLAN.md §1.7 (scenario / admission / attitude
  styles ask what the user actually does online, not only what they are).

Phrasing mix is deliberate (PLAN.md §5): `plain` items are personality
statements; `situated` items live inside social-media behavior. The whole
bank honors the §5c content rule: no weapons, no drugs, no violence,
nothing super offensive — in items or copy. It is a quiz, never a "test".

Tuple format per item:
    (text, keyed_direction, style, phrasing, facet, source, pair_group)
keyed_direction: +1 agreement raises the dimension, -1 lowers it.
Items are listed highest-information first within each dimension; the
seed loader turns list position into information_rank.
"""

IPIP50 = "IPIP (public domain) — IPIP-50 Big Five factor markers (Goldberg)"
IPIP_NEO = "IPIP (public domain) — IPIP-NEO facet items"
IPIP_HH = "IPIP (public domain) — IPIP pool Honesty-Humility proxy scales"
ORIGINAL = "original"

ITEMS = {
    # ------------------------------------------------------------------
    "boldness": [
        ("Am the life of the party.", 1, "likert", "plain", "sociability", IPIP50, None),
        ("Feel comfortable around people.", 1, "likert", "plain", "sociability", IPIP50, None),
        ("Start conversations.", 1, "likert", "plain", "assertiveness", IPIP50, None),
        ("Talk to a lot of different people at parties.", 1, "likert", "plain", "sociability", IPIP50, None),
        ("Don't mind being the center of attention.", 1, "likert", "plain", "assertiveness", IPIP50, None),
        ("Don't talk a lot.", -1, "likert", "plain", "sociability", IPIP50, None),
        ("Keep in the background.", -1, "likert", "plain", "sociability", IPIP50, None),
        ("Have little to say.", -1, "likert", "plain", "assertiveness", IPIP50, None),
        ("Don't like to draw attention to myself.", -1, "likert", "plain", "assertiveness", IPIP50, None),
        ("Am quiet around strangers.", -1, "likert", "plain", "sociability", IPIP50, None),
        ("Take charge.", 1, "likert", "plain", "assertiveness", IPIP_NEO, None),
        ("Know how to captivate people.", 1, "likert", "plain", "assertiveness", IPIP_NEO, None),
        ("Try to lead others.", 1, "likert", "plain", "assertiveness", IPIP_NEO, None),
        ("Love large parties.", 1, "likert", "plain", "sociability", IPIP_NEO, None),
        ("Enjoy being part of a crowd.", 1, "likert", "plain", "sociability", IPIP_NEO, None),
        ("Wait for others to lead the way.", -1, "likert", "plain", "assertiveness", IPIP_NEO, None),
        ("Let others make the decisions.", -1, "likert", "plain", "assertiveness", IPIP_NEO, None),
        ("Prefer to be alone.", -1, "likert", "plain", "sociability", IPIP_NEO, None),
        ("I start conversations with people I have just met.", 1, "likert", "plain", "sociability", ORIGINAL, "cp_boldness"),
        ("Meeting new people, I usually hang back until they come to me.", -1, "likert", "plain", "sociability", ORIGINAL, "cp_boldness"),
    ],
    # ------------------------------------------------------------------
    "warmth": [
        ("Am interested in people.", 1, "likert", "plain", "compassion", IPIP50, None),
        ("Sympathize with others' feelings.", 1, "likert", "plain", "compassion", IPIP50, None),
        ("Have a soft heart.", 1, "likert", "plain", "compassion", IPIP50, None),
        ("Take time out for others.", 1, "likert", "plain", "compassion", IPIP50, None),
        ("Feel others' emotions.", 1, "likert", "plain", "compassion", IPIP50, None),
        ("Make people feel at ease.", 1, "likert", "plain", "warmth", IPIP50, None),
        ("Feel little concern for others.", -1, "likert", "plain", "compassion", IPIP50, None),
        ("Insult people.", -1, "likert", "plain", "warmth", IPIP50, None),
        ("Am not interested in other people's problems.", -1, "likert", "plain", "compassion", IPIP50, None),
        ("Am not really interested in others.", -1, "likert", "plain", "compassion", IPIP50, None),
        ("Love to help others.", 1, "likert", "plain", "altruism", IPIP_NEO, None),
        ("Am concerned about others.", 1, "likert", "plain", "altruism", IPIP_NEO, None),
        ("Inquire about others' well-being.", 1, "likert", "plain", "compassion", IPIP_NEO, None),
        ("Know how to comfort others.", 1, "likert", "plain", "compassion", IPIP_NEO, None),
        ("Am on good terms with nearly everyone.", 1, "likert", "plain", "warmth", IPIP_NEO, None),
        ("Am indifferent to the feelings of others.", -1, "likert", "plain", "compassion", IPIP_NEO, None),
        ("Respect others' feelings.", 1, "likert", "plain", "warmth", IPIP_NEO, None),
        ("Take no interest in the problems of others.", -1, "likert", "plain", "altruism", IPIP_NEO, None),
        ("When a friend is struggling, helping them jumps to the top of my list.", 1, "likert", "plain", "altruism", ORIGINAL, "cp_warmth"),
        ("Other people's problems are usually not mine to carry.", -1, "likert", "plain", "altruism", ORIGINAL, "cp_warmth"),
    ],
    # ------------------------------------------------------------------
    "drive": [
        ("Am always prepared.", 1, "likert", "plain", "organization", IPIP50, None),
        ("Pay attention to details.", 1, "likert", "plain", "industriousness", IPIP50, None),
        ("Get chores done right away.", 1, "likert", "plain", "industriousness", IPIP50, None),
        ("Like order.", 1, "likert", "plain", "organization", IPIP50, None),
        ("Follow a schedule.", 1, "likert", "plain", "organization", IPIP50, None),
        ("Am exacting in my work.", 1, "likert", "plain", "industriousness", IPIP50, None),
        ("Leave my belongings around.", -1, "likert", "plain", "organization", IPIP50, None),
        ("Make a mess of things.", -1, "likert", "plain", "organization", IPIP50, None),
        ("Often forget to put things back in their proper place.", -1, "likert", "plain", "organization", IPIP50, None),
        ("Shirk my duties.", -1, "likert", "plain", "industriousness", IPIP50, None),
        ("Work hard.", 1, "likert", "plain", "industriousness", IPIP_NEO, None),
        ("Carry out my plans.", 1, "likert", "plain", "self-discipline", IPIP_NEO, None),
        ("Complete tasks successfully.", 1, "likert", "plain", "industriousness", IPIP_NEO, None),
        ("Do more than what's expected of me.", 1, "likert", "plain", "industriousness", IPIP_NEO, None),
        ("Find it difficult to get down to work.", -1, "likert", "plain", "self-discipline", IPIP_NEO, None),
        ("Waste my time.", -1, "likert", "plain", "self-discipline", IPIP_NEO, None),
        ("Need a push to get started.", -1, "likert", "plain", "self-discipline", IPIP_NEO, None),
        ("Jump into things without thinking.", -1, "likert", "plain", "deliberation", IPIP_NEO, None),
        ("I finish what I start, even when it stops being fun.", 1, "likert", "plain", "self-discipline", ORIGINAL, "cp_drive"),
        ("I often leave projects half-done once the excitement fades.", -1, "likert", "plain", "self-discipline", ORIGINAL, "cp_drive"),
    ],
    # ------------------------------------------------------------------
    "steadiness": [
        ("Am relaxed most of the time.", 1, "likert", "plain", "calm", IPIP50, None),
        ("Seldom feel blue.", 1, "likert", "plain", "calm", IPIP50, None),
        ("Get stressed out easily.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Worry about things.", -1, "likert", "plain", "anxiety", IPIP50, None),
        ("Am easily disturbed.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Get upset easily.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Change my mood a lot.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Get irritated easily.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Have frequent mood swings.", -1, "likert", "plain", "volatility", IPIP50, None),
        ("Often feel blue.", -1, "likert", "plain", "calm", IPIP50, None),
        ("Am not easily frustrated.", 1, "likert", "plain", "calm", IPIP_NEO, None),
        ("Remain calm under pressure.", 1, "likert", "plain", "calm", IPIP_NEO, None),
        ("Panic easily.", -1, "likert", "plain", "anxiety", IPIP_NEO, None),
        ("Become overwhelmed by events.", -1, "likert", "plain", "anxiety", IPIP_NEO, None),
        ("Feel threatened easily.", -1, "likert", "plain", "anxiety", IPIP_NEO, None),
        ("Lose my temper.", -1, "likert", "plain", "volatility", IPIP_NEO, None),
        ("Get angry easily.", -1, "likert", "plain", "volatility", IPIP_NEO, None),
        ("Criticism rolls off me pretty quickly.", 1, "likert", "situated", "calm", ORIGINAL, "cp_steadiness"),
        ("A harsh comment can replay in my head for days.", -1, "likert", "situated", "calm", ORIGINAL, "cp_steadiness"),
    ],
    # ------------------------------------------------------------------
    "curiosity": [
        ("Have a rich vocabulary.", 1, "likert", "plain", "intellect", IPIP50, None),
        ("Have a vivid imagination.", 1, "likert", "plain", "imagination", IPIP50, None),
        ("Have excellent ideas.", 1, "likert", "plain", "intellect", IPIP50, None),
        ("Am quick to understand things.", 1, "likert", "plain", "intellect", IPIP50, None),
        ("Use difficult words.", 1, "likert", "plain", "intellect", IPIP50, None),
        ("Spend time reflecting on things.", 1, "likert", "plain", "intellect", IPIP50, None),
        ("Am full of ideas.", 1, "likert", "plain", "imagination", IPIP50, None),
        ("Have difficulty understanding abstract ideas.", -1, "likert", "plain", "intellect", IPIP50, None),
        ("Am not interested in abstract ideas.", -1, "likert", "plain", "intellect", IPIP50, None),
        ("Do not have a good imagination.", -1, "likert", "plain", "imagination", IPIP50, None),
        ("Am curious about many different things.", 1, "likert", "plain", "intellect", IPIP_NEO, None),
        ("Love to think up new ways of doing things.", 1, "likert", "plain", "imagination", IPIP_NEO, None),
        ("Like to solve complex problems.", 1, "likert", "plain", "intellect", IPIP_NEO, None),
        ("Love to read challenging material.", 1, "likert", "plain", "intellect", IPIP_NEO, None),
        ("Believe in the importance of art.", 1, "likert", "plain", "aesthetics", IPIP_NEO, None),
        ("Avoid philosophical discussions.", -1, "likert", "plain", "intellect", IPIP_NEO, None),
        ("Am not interested in theoretical discussions.", -1, "likert", "plain", "intellect", IPIP_NEO, None),
        ("Have difficulty imagining things.", -1, "likert", "plain", "imagination", IPIP_NEO, None),
    ],
    # ------------------------------------------------------------------
    "straightness": [
        ("Keep my promises, even small ones.", 1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Follow rules even when nobody is watching.", 1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Would rather lose than win by bending the rules.", 1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Give back extra change I was handed by mistake.", 1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Admit my mistakes openly.", 1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Would never take something that is not mine.", 1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Treat everyone the same, no matter their status.", 1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Am uncomfortable boasting about my own achievements.", 1, "likert", "plain", "modesty", IPIP_HH, None),
        ("Downplay my successes so others feel comfortable.", 1, "likert", "plain", "modesty", IPIP_HH, None),
        ("Say what people want to hear to keep things smooth.", -1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Exaggerate my achievements when it helps me.", -1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Would use a loophole to get ahead of others.", -1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Take credit for work the group did together.", -1, "likert", "plain", "modesty", IPIP_HH, None),
        ("Bend the truth when it gets me something I want.", -1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Let people believe I know more than I do.", -1, "likert", "plain", "sincerity", IPIP_HH, None),
        ("Think my time is worth more than other people's.", -1, "likert", "plain", "modesty", IPIP_HH, None),
        ("Would keep quiet about an error that benefited me.", -1, "likert", "plain", "fairness", IPIP_HH, None),
        ("Use flattery to get ahead.", -1, "likert", "plain", "sincerity", IPIP_HH, None),
    ],
    # ------------------------------------------------------------------
    # Social-presentation dimensions — ORIGINAL items written for Jax.
    # Styles follow PLAN.md §1.7: scenario / admission / attitude items
    # about what the user actually does online.
    # ------------------------------------------------------------------
    "heat": [
        ("When a post I strongly disagree with is going viral, I jump in with my take right away.", 1, "scenario", "situated", "spice", ORIGINAL, None),
        ("I have posted a reply mainly to stir the pot.", 1, "admission", "situated", "spice", ORIGINAL, None),
        ("I am fine with a reply of mine ruffling some feathers.", 1, "likert", "situated", "spice", ORIGINAL, None),
        ("I say what I think even if it starts an argument.", 1, "likert", "plain", "spice", ORIGINAL, None),
        ("When someone comes at me in the comments, I match their energy.", 1, "scenario", "situated", "spice", ORIGINAL, None),
        ("If a thread gets heated, I would rather watch than wade in.", -1, "likert", "situated", "spice", ORIGINAL, None),
        ("I have softened or deleted a post because I worried how people would react.", -1, "admission", "situated", "spice", ORIGINAL, None),
        ("I am comfortable posting a take I know will be unpopular.", 1, "likert", "situated", "spice", ORIGINAL, "cp_heat"),
        ("If a take of mine might upset people, I keep it to myself.", -1, "likert", "situated", "spice", ORIGINAL, "cp_heat"),
    ],
    # ------------------------------------------------------------------
    "humor": [
        ("I reach for a joke or a meme before I reach for a serious reply.", 1, "likert", "situated", "playful", ORIGINAL, None),
        ("My humor lands best when it is deadpan — no smile, no warning.", 1, "likert", "plain", "dry", ORIGINAL, None),
        ("A little well-aimed sarcasm makes a thread better.", 1, "likert", "situated", "sarcastic", ORIGINAL, None),
        ("I would rather be the comment that makes someone's day than the one that wins the thread.", 1, "likert", "situated", "wholesome", ORIGINAL, None),
        ("People who know me would say I am funny on purpose.", 1, "likert", "plain", "playful", ORIGINAL, None),
        ("I have a reaction image or gif for almost every situation.", 1, "likert", "situated", "playful", ORIGINAL, None),
        ("Jokes in serious threads usually annoy me.", -1, "likert", "situated", "wholesome", ORIGINAL, None),
    ],
    # ------------------------------------------------------------------
    "community_focus": [
        ("Most of what I post is about lifting other people up, not promoting myself.", 1, "likert", "situated", "community", ORIGINAL, None),
        ("I boost other creators more often than I post my own stuff.", 1, "likert", "situated", "community", ORIGINAL, None),
        ("I get more joy from a friend's win than from my own good numbers.", 1, "likert", "plain", "community", ORIGINAL, None),
        ("I have shared someone else's post even when it competed with my own.", 1, "admission", "situated", "community", ORIGINAL, None),
        ("When a smaller account makes something great, sharing it comes before posting my own thing that day.", 1, "scenario", "situated", "community", ORIGINAL, None),
        ("My feed should mostly be my own work and my own news.", -1, "likert", "situated", "self", ORIGINAL, None),
        ("Building my own name is the main reason I post.", -1, "likert", "plain", "self", ORIGINAL, None),
        ("I regularly share other people's work to my own audience.", 1, "likert", "situated", "community", ORIGINAL, "cp_community"),
        ("My page is for my own content first; sharing others is rare.", -1, "likert", "situated", "self", ORIGINAL, "cp_community"),
    ],
    # ------------------------------------------------------------------
    "cadence": [
        ("I like posting a little every day rather than saving it all up.", 1, "likert", "situated", "steady", ORIGINAL, None),
        ("When something happens in my world, I post about it while it is still fresh.", 1, "likert", "situated", "fast", ORIGINAL, None),
        ("I reply to comments within the hour, most of the time.", 1, "likert", "situated", "fast", ORIGINAL, None),
        ("A quiet week on my accounts feels wrong to me.", 1, "likert", "situated", "steady", ORIGINAL, None),
        ("I would rather post rarely and make every post count.", -1, "likert", "situated", "deliberate", ORIGINAL, None),
        ("I have drafted posts and sat on them for days before deciding.", -1, "admission", "situated", "deliberate", ORIGINAL, None),
        ("I batch my posting into one or two set times and ignore the apps otherwise.", -1, "likert", "situated", "deliberate", ORIGINAL, None),
    ],
}

DIMENSIONS = list(ITEMS.keys())
TRAIT_DIMENSIONS = ["boldness", "warmth", "drive", "steadiness", "curiosity", "straightness"]
SOCIAL_DIMENSIONS = ["heat", "humor", "community_focus", "cadence"]
