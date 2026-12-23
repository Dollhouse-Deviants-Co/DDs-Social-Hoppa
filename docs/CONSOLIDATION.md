# Consolidation Note — Batch 0 (Dec 23, 2026)

This repository is the single surviving home of DD's - Social Hoppa'™. It was
reached by **renaming Social-Hoppa-2** (the repo that held the hand-written
Flask backend) and converging everything into it — not by creating a new
repo. Its earlier commit history is Sonja's original work and is preserved.

## What came from where

| Source | What migrated | Where it lives now |
|---|---|---|
| `Social-Hoppa-2` (this repo, pre-rename) | Flask app-factory pattern (`main.py`), `extensions.py`, User/SocialConnection model shape, the X/Twitter OAuth 2.0 + PKCE connect flow (`twitter_routes.py`), `global_rules.md` dev rules | `backend/` (cleaned, see fixes below); rules at `docs/global_rules.md` |
| `Social-Hoppa--Social-Media-Management-App` (Emergent export) | `design_guidelines.json` only | `docs/design_guidelines.json` |
| Jax persona spec (Apr 2026, via the planning audit's Google pull) | "Jax" — Social Hoppa' A.I. Personas: three persona variants (Strategist / Trend-Setter / Disruptor), behavioral flows, Street Dictionary UI copy | `docs/jax-persona-spec.txt` |

## Fixes applied to the seed during consolidation

- **Token encryption:** Social-Hoppa-2 stored OAuth access/refresh tokens as
  plain-text columns. Tokens are now Fernet-encrypted at rest
  (`backend/app/crypto.py`); the database only holds ciphertext.
- **Demo-user fallback removed:** the old Twitter callback auto-created
  `demo@example.com` with `password_hash='dummy'` when nobody was logged in.
  Connect flows now require a logged-in Hoppa' user and return 401 otherwise.
- **Insecure secret fallback removed:** the old `'dev-key-only-not-for-prod'`
  FLASK_SECRET_KEY default is gone. The app refuses to boot without
  `FLASK_SECRET_KEY` and `TOKEN_ENCRYPTION_KEY` set.
- **Packaging basics added:** `backend/requirements.txt` and `.env.example`
  (Social-Hoppa-2 had neither), a real README, and a test suite.

## What was discarded

- The Emergent repo's entire template: FastAPI + MongoDB demo backend, stock
  CRA landing page, ~50 unmodified shadcn/ui components, and its
  ~120-package kitchen-sink requirements file. Only the design guidelines
  were product-specific.
- Social-Hoppa-2's AI Studio frontend (an empty `<div>` in a stock Vite
  shell) — replaced by the fresh React + Vite shell under `frontend/`.
- The Minion/Base44 start (third beginning, working name) — no Hoppa'
  branding or product code in it; its exports remain in the planning audit
  archive only, not in this repo.

## End state

One repo. The Emergent repository was deleted after its one salvageable file
was copied here. Planning and research records (audit, quiz plan, age /
competitor / international / relationship-data research, packaging research)
live with the project documentation, outside this repo.
