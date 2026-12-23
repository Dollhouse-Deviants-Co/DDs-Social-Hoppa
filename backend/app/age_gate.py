"""Age gate — DECIDED Dec 22, 2026 (Sonja): 16+ floor, designed 16–17 teen tier.

- Under 16: registration is rejected. No account is created.
- 16–17: account created with teen_tier=True (drives the high-privacy
  defaults designed in AGE-RESEARCH.md).
- 18+: normal account, teen_tier=False.
"""
from datetime import date

MINIMUM_AGE = 16
ADULT_AGE = 18


def compute_age(dob: date, today: date = None) -> int:
    today = today or date.today()
    years = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        years -= 1
    return years


def age_tier(dob: date, today: date = None) -> str:
    """Return 'under', 'teen', or 'adult' for a date of birth."""
    age = compute_age(dob, today)
    if age < MINIMUM_AGE:
        return "under"
    if age < ADULT_AGE:
        return "teen"
    return "adult"
