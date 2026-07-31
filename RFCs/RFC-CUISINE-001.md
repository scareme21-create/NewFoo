# RFC-CUISINE-001 — Request-time cuisine preference as a soft BASE module (`m_cuisine_pref`)
- **Status:** APPLIED (2026-07-31, validate.py 61/61) — `m_cuisine_pref` + `conf_palette` damping live; `plan.tsx` selection not yet sent on `/v1/recommend` (separate wiring decision)
- **Author:** Claude.ai design, for Claude Code implementation
- **Date:** 2026-07-30
- **Type:** new BASE module + context-aware conf_k use (frozen-layer addition, per Core Spine §B8/§B9)
- **Affects:** `ghar_re/scoring.py` (`m_cuisine_pref` + context-aware `conf` on `m_palette`),
  `ghar_api/app/models.py` (`RecommendRequest` cuisine field), `config/base_weights.yaml`
  (`W_CUISINE_PREF` + `PALETTE_DAMP_ON_CUISINE`), `foofoo/src/app/plan.tsx` (filter copy)
- **Related:** Core Spine §B8 (module registration) + §B9 (`conf_k` per-module authority hook) + design
  principle 3 ("filters remove, scores rank") + principle 4 ("the user's taps are the truth"), §B1
  `m_palette`, §1 §4 `S_pref` (multi-level tag learning), RFC-CADENCE-001 (`m_cadence`/`W_CADENCE`
  precedent), RFC-CUISINE-002 (`/v1/cuisines` filter source — SEPARATE; run BEFORE this), SP-F1 (v2)
## 1. Why this RFC exists
The Plan cuisine filter is display-only: selections aren't sent to the engine and `RecommendRequest`
has no cuisine field. This RFC wires the selected cuisine group(s) into RANKING as a soft preference —
never a hard filter. Cuisine fits none of the A1–A6 eligibility classes (A6 is spoken for by calories);
it answers "how desirable right now," not "can this be shown" (principle 3). No A7 is created.
## 2. Why soft-prefer, never hard-exclude (frozen decision)
Cuisine preference is a MOVING signal, not a stable constraint. A hard exclude freezes a one-moment tap
into a permanent wall and blocks the engine from ever surfacing a dish the household later loves. A soft
mechanism re-ranks without walling anything off, degrades to preference-weighting (not empty pools) when
the pool is thin, and respects the resilience rule (fail-closed under-fill is for SAFETY filters;
cuisine is not safety). Session-scoped, positive-influence only. Commits the UI to preference framing (§5).
## 3. Design
### 3.1 The additive module (simple, testable — does the surfacing)
Register a new BASE module per §B8, as `m_cadence`/`m_prior` were:
m_cuisine_pref(x | ctx) = 1.0 if x.cuisine_group ∈ ctx.selected_cuisine_groups
= 0.0 otherwise (incl. when no cuisine filter is set)
BASE += W_CUISINE_PREF · conf_k · m_cuisine_pref (conf_k = 1.0 in v1, §B9)
- **Keys on `dish.cuisine_group`** — the 22-row master granularity the user selects. This is a DIFFERENT
  granularity from `m_palette`'s 8-zone `GROUP_ZONE` (§B1), deliberately.
- **Positive-influence only:** matching dishes are boosted; non-matching are NOT demoted by this term.
- **Inert by default:** empty/absent selection → 0 for every dish.
### 3.2 Composes with `m_palette`, never replaces it (orthogonality)
`m_palette` = the household's regional prior (zone, derived). `m_cuisine_pref` = today's explicit request
(group, session). Both contribute additively to BASE; the explain payload shows them as SEPARATE terms.
Do not merge them or route cuisine through `m_palette`'s zone logic.
### 3.3 Making an explicit request materially compete with the home prior — FROZEN INVARIANT, tunable numbers
**What is frozen (the behavioural contract — this does NOT change on retune):**
An explicit cuisine request must MATERIALLY COMPETE WITH — not merely nudge within — the home-palette
prior. Proof-test (frozen acceptance): for a North-palette household selecting "South Indian" at dinner,
the generated 7 must visibly LEAN toward South Indian dishes, while home (North) dishes still appear
lower in the list and no dish is excluded. If a future weight change breaks this test, the change is
wrong — re-tune to satisfy the test, don't weaken the invariant.
**What is tunable (numbers, expressed RELATIVE to `W_PALETTE` so they travel if palette moves):**
Two config values in `base_weights.yaml` (edit-in, following `W_CADENCE`; do NOT rewrite the file / drop
existing keys):
- `W_CUISINE_PREF` — default **0.90**, documented as "≈ 0.9 × `W_PALETTE`(=1.00)": cuisine authority just
  below the palette anchor, so an explicit request wins on a strong lean without a wipeout.
- `PALETTE_DAMP_ON_CUISINE` — default **0.60**: when (and only when) a cuisine filter is present,
  `m_palette`'s per-module authority is reduced via its existing `conf_k` hook (§B9):
  `conf_palette = 1.0 if not ctx.selected_cuisine_groups else PALETTE_DAMP_ON_CUISINE`.
**Why the dampening, not just a bigger boost (the reviewer's insight, adopted):** an explicit "show me
South Indian" doesn't mean the household stopped being North Indian — it means "for THIS request, care
less about my normal regional prior." That is precisely a `conf_k` authority reduction, which §B9's hook
exists for — native to the spine, not a bolt-on. The additive boost (§3.1) does the SURFACING; the
dampening lowers the competing prior's authority so the request lands. Worked (North→South, dinner,
right-slot, defaults): North dish = palette 1.0·0.6 + slot 0.60 = 1.20; South dish = palette 0.15·0.6 +
slot 0.60 + cuisine 0.90 = 1.59 → South leans clearly, North still present. Boost-alone (no dampening)
also passes the invariant but more narrowly; the dampening makes the lean robust to later `W_PALETTE`
changes, which is the point.
**Off-switches:** `W_CUISINE_PREF: 0` disables the boost; `PALETTE_DAMP_ON_CUISINE: 1.0` disables the
dampening (palette authority unchanged even when cuisine is selected). Either can be set independently.
### 3.4 Request field, validation, session scope
- `RecommendRequest` gains optional `cuisine_groups: list[str]` (default empty/None → fully inert).
- **Validation:** list-of-strings at the boundary (Pydantic). Valid-string-but-not-a-real-master-group
  values are SILENTLY INERT (match nothing), NOT a 400 — soft signal fails open.
- **Session-scoped:** NEVER mutates `user_profile` or any standing field.
### 3.5 Log the selection as an ad-hoc deviation + its strength (v2 training breadcrumb)
When a cuisine filter is present, persist to the event layer as `event_source='adhoc_filter'` (NOT
dropped after the request): the applied `cuisine_groups` AND the **selection count** as a request-strength
signal (1 cuisine = very strong intent; many = diffuse). VERIFY the best home (attach to the existing
`recommendation_pull` event context vs a separate `signal_event` row) against the live schema and report
which was used — do not invent a table. This is the training signal the SP-F1 affinity model consumes (§7).
## 4. Safety / eligibility unchanged
A1–A6 run exactly as today; both `m_cuisine_pref` and the dampening only re-rank survivors. A household
with a cuisine selection can still receive non-selected dishes when the pool is thin — correct soft-prefer
behaviour, not a bug.
## 5. UI copy alignment (part of THIS RFC)
The engine is soft-prefer, so the Plan filter copy must read as PREFERENCE, not exclusion. Audit
`plan.tsx`'s cuisine-filter label/heading; if it says "Only these cuisines," change to "Prefer these" /
"Lean toward these." Shipping soft-boost under exclusion-worded copy makes an unselected cuisine in a thin
pool look like a bug. (RFC-CUISINE-002 also touches `plan.tsx` — run 002 FIRST, then this copy edit lands
on the already-fetch-based filter.)
## 6. Acceptance criteria
- [ ] No cuisine selection → recommend output BYTE-IDENTICAL to pre-RFC: `m_cuisine_pref`=0 for all AND
      `conf_palette`=1.0 (dampening inert). The cross-module dependency (§3.3) must NOT touch the default path.
- [ ] With a selection → matching-`cuisine_group` dishes get `+W_CUISINE_PREF`; `m_palette`'s authority is
      reduced by `PALETTE_DAMP_ON_CUISINE`; non-matching dishes are not demoted by the cuisine term.
- [ ] **Frozen invariant test:** North-palette household selecting South Indian at dinner → the 7 visibly
      lean South Indian, North dishes still present lower, nothing excluded.
- [ ] Never excludes: a constrained household (Jain + allergy) with a cuisine selection on a thin slot
      still returns as many plates as A1–A6 allow, including off-cuisine dishes.
- [ ] `m_cuisine_pref` and `m_palette` appear as separate explain terms; cuisine keys on `cuisine_group`,
      not the 8-zone map.
- [ ] Unknown/invalid cuisine_group values are inert, not a 400.
- [ ] Applied `cuisine_groups` + selection count persisted as `adhoc_filter` (mechanism verified +
      reported); never mutates `user_profile`.
- [ ] `W_CUISINE_PREF: 0.90` and `PALETTE_DAMP_ON_CUISINE: 0.60` added to `base_weights.yaml` by edit
      (existing keys incl. `W_CADENCE` intact); loaded→validated→frozen; both off-switches work.
- [ ] Plan filter copy reads as preference, not exclusion.
- [ ] Determinism: same profile+context+selection → identical output across 10 runs.
- [ ] `validate.py`: passes, zero regressions against the pre-RFC green baseline.
## 7. Non-goals & follow-ups
Non-goals (do NOT build now):
- No hard filter / A7.
- No related-cuisine / adjacency partial-boost tier (needs a real 22-group adjacency source; single-tier now).
- No adaptive-by-count boost SCALING (count is LOGGED per §3.5, but does not scale the v1 weight).
- No profile mutation; no `S_pref` change (v1-inert).
Follow-ups:
- **SP-F1 (v2) — learned cuisine AFFINITY (not aversion).** From the `adhoc_filter` logs (§3.5) + tap/
  not-tap history, v2 `S_pref` learns a MULTI-LEVEL, SIGNED affinity — at dish / cuisine / parent-cuisine /
  region granularity — via the frozen §1 §4 tag mechanism (`a_user ± eta·taghot(x)`). Rationale (frozen
  intent): people reject DISHES, not cuisines — rejecting idli is not "dislikes South Indian" (they may
  love dosa/appam). So negative signal must emerge as low affinity on the specific tags/levels observed
  (e.g. "dislikes fermented-breakfast"), expressed as demotion, NEVER a coarse whole-cuisine wall, and
  always reversible. Register against SP-F1 in the Core Spine register. The v1 positive boost (this RFC)
  and the v2 signed affinity are two ends of one pipe; this RFC banks the training signal.
- Related-cuisine tier + adaptive-count scaling — config-gated, on real usage data.
## 8. Rollback
Remove `parts["cuisine_pref"]` from `base_score` and the context-aware `conf_palette` (restore
`conf_palette=1.0` unconditionally); drop `W_CUISINE_PREF` + `PALETTE_DAMP_ON_CUISINE` and the
`RecommendRequest.cuisine_groups` field; revert the `plan.tsx` copy. No schema/migration change.
