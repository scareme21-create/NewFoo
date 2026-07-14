# RFC-ONBOARD-001 — Reconcile Onboarding Contract to Canonical 5-Screen Flow

- **Status:** APPLIED (2026-07-14; §4 steps 1–7 landed, validation 16/16 green — see CHANGELOG.md. No commit: Ghar/Code is not a git repo.)
- **Author:** Doom (via Claude planning session, thread #084)
- **Date:** 2026-07-10
- **Affects:** `ghar_re/` (engine filters), `config/filters.yaml`, `ghar_api/` (onboarding endpoint + θ construction), DB profile storage, engine validation harness
- **Type:** Spec correction (frozen-layer change → RFC-tracked, not a silent edit)
- **Related:** Core Spine FROZEN §S2 PART A (A1/A2 hard filters); D1–D7 FROZEN §D6 (constraint profile), §D5 (age floors), §D1 (income proxy)

---

## 1. Why this RFC exists

The canonical Ghar onboarding has, since the June 20 design thread, comprised a fixed set of questions capturing (among others) diet type, non-veg preferences, veg-only days, Jain restrictions, and allergens. During codification into the frozen RE v1.0 spec, the **diet model was simplified** relative to the canonical onboarding:

- The canonical onboarding presents diet as **five first-class choices**: Veg, Eggetarian, Non-veg, **Jain**, **Vegan**.
- The frozen spec encoded diet as **three values** (`veg`, `eggetarian`, `non_veg`) with **Jain as a separate boolean flag** (`is_jain`) and **Vegan not modeled** in the filter layer.
- The canonical onboarding also collects **granular Jain restrictions** (which specific elements are avoided); the frozen engine uses a **single precomputed `jain_compatible` flag**.

This divergence was never surfaced for sign-off. Because the backend + engine were built and validated against the *spec's* version, the frontend cannot be built until the contract is reconciled. **Decision: the canonical 5-screen onboarding flow is the source of truth; spec/API/engine/config/DB reconcile to it.**

This RFC records the correction and the per-gap depth decisions.

---

## 2. Scope — six gaps and their decisions

| # | Gap | Decision | Layer(s) touched |
|---|-----|----------|------------------|
| 1 | Diet as 5 types (add Jain, Vegan) | **FULL implement** | engine A1, config, API, validation |
| 2 | Granular Jain restrictions (per-element) | **COLLECT-ONLY** (store; engine keeps strict flag) | API, DB |
| 3 | Conditional Q2 (working professionals by household type) | API-layer only | API |
| 4 | Age as eldest/youngest ranges | API + D5 shape | API, D5 input mapping |
| 5 | Q4 phone-location (skippable) | API-layer only | API |
| 6 | Medical conditions / allergies | Already aligned; confirm mapping | API |

Gaps 1 and 4 are the only ones touching frozen scoring logic. Gaps 2/3/5/6 are contract/plumbing changes that must not alter scoring behaviour.

---

## 3. Detailed changes

### GAP 1 — Diet 5-types (FULL)

**Intent:** UI collects one of {Veg, Eggetarian, Non-veg, Jain, Vegan}. Engine must honor all five correctly as hard filters.

**Mapping rule (API → θ):**
```
UI diet choice   → profile.diet      + flags
------------------------------------------------
Veg              → veg
Eggetarian       → eggetarian
Non-veg          → non_veg           (+ meat_exclusions from non-veg prefs)
Jain             → veg               + is_jain = true
Vegan            → veg               + is_vegan = true
```
Rationale: Jain and Vegan are dietary *specializations of veg* at the filter level. This preserves the existing veg machinery and adds two orthogonal flags rather than expanding the base diet enum destructively.

**Engine (`ghar_re/`) — A1 filter change:**
- Existing A1 keeps dishes where `derived_diet` matches household diet.
- ADD a **vegan branch**: if `H.is_vegan`, additionally require `dish.vegan` to be true. (Column already present on all 810 dishes — this reads existing data, derives nothing new.)
  - **Type note (corrected during execution):** the RFC originally wrote `dish.vegan == 'Y'` from the CSV. In the live catalogue `dish.vegan` is a real **boolean** column (281 true / 529 false), loaded as a Python `bool` by `catalogue.py`. The engine branch therefore tests the boolean (`not dish.vegan → reject`), NOT `== 'Y'`. Engine's actual type wins.
- Jain continues to route through the existing A2 filter (unchanged) — see note below.

**Config (`config/filters.yaml`) change:**
```
# BEFORE
A1_diet: [veg, eggetarian, non_veg]     # + meat_exclusions; veg_day applies veg for that day

# AFTER
A1_diet: [veg, eggetarian, non_veg]     # base diet enum unchanged
A1_vegan: dish.vegan is true if H.is_vegan    # NEW: vegan is veg + this predicate (dish.vegan is a boolean col — see type note above)
# (Jain unchanged — remains A2_jain, driven by is_jain, now also set when diet=Jain)
```
Note: base diet enum stays three values *by design* — Jain/Vegan are flags layered on veg, not new enum members. This keeps A1 minimally changed and avoids touching non-veg/egg logic.

**Validation harness — ADD checks:**
- Vegan household: assert no returned dish has `vegan != 'Y'` across a full 7-plate generation.
- Jain-as-diet: assert diet=Jain produces identical eligible set to (diet=veg + is_jain=true) — confirms the mapping is behaviour-preserving.
- Re-run ALL existing safety checks (veg/eggetarian/Jain/allergen obedience) — must stay green.

### GAP 2 — Granular Jain restrictions (COLLECT-ONLY)

**Intent:** Capture per-element Jain restrictions for v2; do NOT change engine filtering in v1.

- **API/DB:** store the user's selected restricted elements (potato, onion, garlic, mushroom, radish, all-root) on the household profile. Free-form-safe storage (e.g. a string array / JSON column).
- **Engine:** NO CHANGE. Continue using strict `jain_compatible == 'Y'` for any Jain household. This is deliberately *conservative* (may over-filter for users who avoid fewer elements) — a safe miss, not a violation.
- **Mark in code + this RFC** as a v2 activation point: "per-element Jain filtering — data captured from v1, filter logic deferred."

### GAP 3 — Conditional Q2 (API-only)

- UI shows Q2 (working professionals) with option sets varying by Q1 (household type): Single → skip; Couple/Couple+kids → {1,2}; others → {1,2,3+}.
- **API:** accept the resulting integer earner count. D1 income proxy consumes the count exactly as before. NO engine change.
- Guard: if Q2 skipped (Single), default earner count per existing D1 handling (do not break the proxy).

### GAP 4 — Age eldest/youngest ranges (API + D5 input)

- UI collects: for Single/Couple/Flatmates → one age range; otherwise → eldest range + youngest range.
- **API:** accept the new shape; normalize to the age-band representation D5 expects.
- **Engine (D5):** D5 already computes spice/texture/heaviness floors from age bands. Change is to *feed* it the derived bands from eldest/youngest, not to change D5's formulas. Confirm most-restrictive-member floor still applies correctly with the two-range input.
- Validation: assert a household with a youngest in the weaning/toddler band still triggers the correct spice/texture floor (existing weaning check should cover; extend if needed).

### GAP 5 — Q4 phone-location skippable (API-only)

- UI attempts phone location (skippable).
- **API:** if location present → derive city → city_tier as today. If skipped → fall back to home-state (Q3) for tier/region derivation. NO engine change; D1/D4 receive a tier/region either way.

### GAP 6 — Medical conditions / allergies (confirm mapping)

- Already aligned with A3 allergen filter + Q11 soft demotion. Confirm the UI's allergen option set maps to the same allergen tokens the catalogue uses. No logic change expected.

---

## 4. Execution order (for Claude Code)

Execute in this order; each step gated by the one before:

1. **Create this RFC** in the repo (record in the relevant Future/RFC register per project convention).
2. **DB:** verify/extend profile storage for (a) granular Jain elements, (b) is_vegan flag, (c) age eldest/youngest, (d) stored diet choice. Migrate if needed (new migration number ≥ 100 per the reserve convention).
3. **Config:** apply the `filters.yaml` change (add `A1_vegan`).
4. **Engine:** implement the A1 vegan branch + confirm Jain-as-diet mapping sets is_jain. No other filter touched.
5. **API:** update onboarding endpoint — accept 5 diet values, granular Jain, conditional Q2, age ranges, location/skip; build θ with the mapping rules above.
6. **Validation:** re-run the full functional + safety suite WITH the new vegan and Jain-mapping checks. Must be all-green before proceeding.
7. **Commit** with a message referencing RFC-ONBOARD-001.

---

## 5. Explicit non-goals (do NOT do in this RFC)

- Do NOT implement per-element Jain filtering in the engine (v2).
- Do NOT change non-veg or eggetarian filter behaviour.
- Do NOT alter scoring, pairing, assemble-7, or any BASE/GAIN logic.
- Do NOT change the base diet enum to include jain/vegan as members (they are flags on veg).
- Do NOT build any frontend screens until steps 1–7 are green.

---

## 6. Acceptance criteria

- [ ] Vegan household never receives a dish with `vegan != 'Y'` (new validation check passes).
- [ ] diet=Jain yields identical eligibility to veg + is_jain (mapping check passes).
- [ ] All pre-existing safety checks (veg/egg/Jain/allergen/weaning) remain green.
- [ ] Onboarding endpoint accepts all five diet values, granular Jain, conditional Q2, age ranges, and location/skip without error.
- [ ] Granular Jain selections persist to the profile (verified by reading back a stored profile).
- [ ] No change to any scoring output for a household whose inputs are expressible in the OLD contract (regression: old-shape profiles score identically).
- [ ] RFC recorded in the project's Future/RFC register.

---

## 7. Rollback

All changes are additive (new flag, new predicate, wider API acceptance). Rollback = revert the `filters.yaml` `A1_vegan` line, the A1 vegan branch, and the API acceptance widening; granular-Jain storage can remain (unused) harmlessly. The regression criterion (§6, last box) guarantees old-shape behaviour is untouched, making rollback low-risk.
