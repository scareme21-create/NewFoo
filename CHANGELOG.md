# Changelog

## RFC-ONBOARD-001 — Onboarding contract reconciliation (5-screen flow) — 2026-07-14

Reconciles the API/engine/config/DB to the canonical 5-screen onboarding: diet as 5 UI
values (Jain/Vegan as flags layered on veg), granular Jain (collect-only), conditional Q2,
age eldest/youngest ranges, skippable location. Executed per the RFC §4 order. Validation:
**16/16** green (11 pre-existing safety checks + vegan obedience, Jain-mapping equivalence,
2 regression checks, and a new weaning check). No scoring/pairing/assemble-7 logic changed.

### DB
- **`migrations/100_onboarding_contract_reconciliation.sql`** (new; feature migrations start at 100+,
  additive only). Adds to `user_profile`: `is_vegan`, `jain_exclusions text[]` (collect-only),
  `age_band_eldest`, `age_band_youngest`, `diet_choice` (+ 5-value CHECK). Applied to Supabase
  (user_profile 27 → 32 columns); idempotent (`ADD COLUMN IF NOT EXISTS`).
- `migrations/README.md` (new): records the 100+ feature-migration convention.

### Config
- `config/filters.yaml`: `config_version` 1.0 → 1.1; added declarative `A1_vegan` predicate.
  Base diet enum stays 3-value. (Descriptive layer — engine filters are in code.)

### Engine (`ghar_re/`)
- `profile.py`: `Theta` gains `is_vegan`; `derive_theta` maps `diet=Jain → veg+is_jain` and
  `diet=Vegan → veg+is_vegan`. Old-shape inputs pass through unchanged (θ identical).
- `filters.py`: A1 vegan branch — `if th.is_vegan and not dish.vegan: reject` (boolean test;
  `dish.vegan` is a real boolean column, NOT `'Y'` — corrected from the CSV-era RFC wording).
- `validate.py`: data-source header adapted to the configured DSN/`./config` (local seed retained
  as fallback); added checks 11 (vegan), 12 (Jain-mapping), 13/13b (regression), 14 (weaning).

### API (`ghar_api/`)
- `app/onboarding.py` (new): `normalize_onboarding()` — 5-screen payload → engine `ans` +
  storage extras. Identity for old-shape payloads. Earner floor (Single/0/None → 1) is a
  documented D1-proxy floor. Granular Jain is stored only, never fed to the engine filter.
- `app/main.py`: `/v1/onboarding` and the `/v1/recommend` inline-profile path call the normalizer.
- `app/db.py`: `upsert_user_and_profile` persists the 5 new columns (write-path unit-tested
  against a fake cursor — no prod write).

### Docs
- `RFCs/REGISTER.md` (new): RFC register. `RFCs/RFC-ONBOARD-001_*.md`: status DRAFT → APPLIED;
  added a type note recording the boolean-vs-`'Y'` correction.

### Not done / follow-ups
- No frontend built (per §5 non-goals).
- Per-element Jain filtering deferred to v2 (data captured now; engine keeps strict `jain_compatible`).
- `Ghar/Code` is not a git repo, so no commit was made — this CHANGELOG is the traceability record.
