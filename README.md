![DD's - Social Hoppa'™](docs/assets/header-card.png)

# DD's - Social Hoppa'™

**The social dashboard with an attitude... yours!**

*A Social Media Management App.*

Other dashboards learn your voice from your old posts. Jax learns it from you — a short personality quiz, taken as the self you choose: who you are, who you were, or who you want to be seen as.

---

## What this is

DD's - Social Hoppa'™ is one dashboard for the social accounts you choose to connect — instead of a dozen separate apps. A trending heat map shows what's moving and where. Commenting, drafting, and scheduling are shaped by **Jax**, the rabbit mascot whose personality *you* train.

Jax is not a generic assistant. Jax is your social presence: how Jax talks, what Jax pays attention to, and how Jax shows up are formed by you — from a personality quiz built on real personality science, from persona presets you can start from and reshape whenever you like, and from dials you can always turn yourself.

## The quiz, honestly

- It is a **quiz** — never a test, never an assessment, never a diagnosis.
- There is **no set number of questions**. Answer 10, answer 150 — Jax works from the first few answers and sharpens as you go. Depth is an option that is there, never a toll.
- There is **no lock-in gate**. Nobody has to finish anything before they can use the app.
- You choose the **stance** each run is taken under: who you are, who you were, how you want to be seen, or how you feel you should be seen. Jax performs the self you designate.
- The quiz is based on and inspired by top personality tools and testing. **It is in no way a substitute for medical and mental health professionals.**

Over time, if you ask, Hoppa' can also show you a mirror: what you self-reported, and what your own activity actually shows — who you are, who you want to be, who you ought to be, and who the world seems to think you are. It is always your choice to look. The app shows the mirror; it doesn't preach.

## Our mission

This app is a **guest in its users' lives**. People trust it with their information, their accounts, their secrets — in a real sense, pieces of their lives. That trust is treated with care, the way a good guest treats a home that isn't theirs:

- **Security in every aspect.** OAuth tokens are encrypted at rest. Passwords are hashed. The least data that can do the job is the data we keep.
- **Your data is yours.** Never sold. Never careless.
- **You stay in control.** Jax proposes; you dispose. Nothing posts in your name without your say.

If this app helps a few people take an honest look at themselves and decide to be a little better — a little friendlier — then it did what it was built for. And if you look in the mirror and like who you see exactly as you are, that's yours too. To each their own.

## Status

**Batch 0 — Foundations (Dec 23, 2026).** This repository is the consolidation of three earlier starts into one (see [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md)):

- Flask + SQLAlchemy backend (PostgreSQL in production, SQLite for local dev), seeded from the original hand-written backend and cleaned: real user auth, **16+ age gate** with a designed 16–17 teen tier, OAuth tokens **encrypted at rest**, no demo-user fallbacks, no insecure default secrets.
- Full schema for the persona system (quiz bank, stance profiles, dimension scores with stored confidence), posts and scheduling, organic interaction signals, and a per-platform capability record — the app only ever promises what a platform actually grants.
- Fresh React + Vite frontend **shell** (the dashboard itself is a later batch), with internationalization structure in from the first commit: language is data, not code, and right-to-left languages are first-class.
- Packaging (decided): Capacitor for Android, Tauri for Linux/Windows desktop. Mobile/tablet first, desktop concurrently. Apple is planned, not built.

## Development

Backend:

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env   # fill in FLASK_SECRET_KEY and TOKEN_ENCRYPTION_KEY
python run.py
```

The app refuses to boot without `FLASK_SECRET_KEY` and `TOKEN_ENCRYPTION_KEY` — there are no insecure defaults, on purpose.

Tests:

```bash
cd backend && python -m pytest tests/ -q
```

Frontend shell:

```bash
cd frontend && npm install && npm run dev
```

---

*Another quality offering from Dollhouse Deviants*

github.com/musclehed03 · dollhousedeviants.com
