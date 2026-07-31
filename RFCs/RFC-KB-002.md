# RFC-KB-002 — Wire `comfort_hero` (KB §R3) into `m_weather` as the regional comfort-set gate

- **Status:** APPLIED (2026-07-31, validate.py 75/75) — a large, intentional narrowing (see §5's
  measured table); negative/demote branches unaffected
- **Author:** Claude.ai spec review (design), for Claude Code implementation
- **Date:** 2026-07-30
- **Type:** behavior change to an existing BASE module (frozen-layer, per Core Spine §B7)
- **Affects:** `ghar_re/scoring.py` (`m_weather` — add regional comfort-set gate on positive branches);
  a new `state → sub-zone` lookup (source per §3.2)
- **Related:** Core Spine FROZEN §B7 (line ~300, "the household's OWN regional comfort hero... NOT a
  generic pan-India pakora"), D1–D7 FROZEN §4 D4 (line 142 blended `region`) + §3 interface table
  (line 80, "weather comfort-hero resolution"), KB v0.2 §R3, `config/knowledge_base.yaml` `comfort_hero`
  section, RFC-KB-001 (KB-F12 deferred blended-region field), RFC-CADENCE-001 (context plumbing)

---

## 1. Why this RFC exists

Core Spine §B7 defines `m_weather` as a signed transient boost/demote that resolves **toward the
household's OWN regional comfort hero** — the spec calls out "NOT a generic pan-India pakora" by name.
The rain-positive branch's literal formula is `+ dishes that are (weather_affinity=rainy OR
fried/comfort) AND in H.regional_comfort_set`. The current `m_weather` in `ghar_re/scoring.py` has
**no regional gate at all**: any dish tagged rainy/fried gets the rain boost, any cooling-tagged dish
gets the heat boost, regardless of the household's region — exactly the "generic pan-India" problem
the spec names. `config/knowledge_base.yaml`'s `comfort_hero` section (KB §R3) already holds the real
per-zone hero lists, loaded and validated at startup (item 6b of the 2026-07-29 audit), but nothing
reads it. This RFC builds that consumer and adds the gate.

## 2. The real gaps the frozen spec doesn't resolve

1. **Sub-zone granularity mismatch.** `comfort_hero` is keyed `condition → zone`, but some conditions
   split by state, not the 6 broad zones the engine tracks (`West_Maharashtra` vs `West_Gujarat`,
   `South_TamilNadu` vs `South_Kerala`, `East_Bengal`), and the splitting is **inconsistent across
   conditions** (rain splits West and South; winter splits West; summer splits nothing). The engine has
   no state-level zone concept today — a new `state → sub-zone` lookup dimension is needed. The spec
   gives no rule for a household outside a split state (e.g. Karnataka in the South rain split).
2. **Coverage gaps.** `summer_heatwave` has no `Central` or `Northeast` entry at all — those households
   get nothing from this table in summer.
3. **Zone semantics.** D4 (line 142) defines a blended `region` field and names it as feeding weather
   comfort-hero resolution — but that field has never been built (RFC-KB-001 confirmed nothing consumes
   it; `m_weather` uses no zone at all today). Whether to build it now or resolve differently is unspecified.
4. **Gating mechanism.** The spec writes `AND in comfort_set` explicitly only on the **rain-positive**
   branch; it is silent on the summer-cooling and winter-warming positive branches, and ties **no**
   regional set to the negative/demote branches. This is an AND (a narrowing), not an additive bonus —
   a real behavior change.

**One clean finding (unlike RFC-KB-001):** all 37 `comfort_hero` tokens are exact live-catalogue slugs
— no combo-token ambiguity. Token matching is not a design problem here; membership is a direct
`dish.slug in comfort_set` test.

## 3. Design

### 3.1 `comfort_set` = UNION(home, local), and it is a BOOLEAN SET — not blended, not weighted, not ranked (Gap 3)

Decision: `m_weather` resolves the household's comfort set as the **union of the home-zone and
local-zone comfort heroes** for the active weather condition — it does **NOT** use D4's blended
`region` field.

Rationale — a mathematical-object argument, consistent with RFC-KB-001 #026:
- `comfort_hero` is consumed as a **boolean set-membership gate** (`dish.slug in comfort_set`). D4's
  `region = zone(Q4) blended with zone(Q3) by blend` is a **continuous scalar blend** — the right
  primitive for `m_palette` (which blends two scalar cuisine-fit scores) but a **category error** on a
  set: "0.7 Maharashtra ∪ 0.3 Bengal" has no meaningful boolean interpretation. Different mathematical
  object → different primitive.
- Home MUST be in the set: unlike `m_prior` (RFC-KB-001 #026), where the `m_palette` anchor
  (W_PALETTE=1.00) already carries the home-lean so a secondary nudge could lean local, `m_weather` is
  the **sole carrier** of the regional-comfort signal — nothing else surfaces rainy-day khichuri for a
  Bengali household in Mumbai. §B7 ("OWN regional comfort hero") plus D4's retain rule (comfort food is
  the archetypal RETAINED category) require home ∈ set. Union includes home while still surfacing local
  heroes for a settled migrant. This is the SAME principle as #026's local-lean applied under a
  different backstop condition (no anchor carrying home here), not a reversal.

**Frozen properties of `comfort_set` (state explicitly to prevent drift):**
- **UNWEIGHTED** — membership is binary. Do NOT assign home=+1.0 / local=+0.7 or any per-source weight.
  (That would re-introduce the scalar-blend category error through a side door.)
- **UNRANKED** — it is `{A, B, C, D}`, never `A=0.9, B=0.6`.
- **DEDUPLICATED** — a true set union, not concatenation; a hero present in both home and local sets
  appears once (guards against later double-counting).
- Non-migrant (home_state and local_state resolve to the same zone): the union collapses to one set —
  behavior for the common case is unchanged.

```python
def _comfort_set(condition, home_state, local_state, comfort_hero):
    def resolve(state):
        cell = comfort_hero.get(condition, {})
        sub   = SUBZONE_OF_STATE.get(state)   # e.g. Maharashtra -> "West_Maharashtra" (§3.2)
        broad = ZONE_OF_STATE.get(state)      # e.g. Maharashtra -> "West"
        if sub and sub in cell: return frozenset(cell[sub])     # most specific
        if broad in cell:       return frozenset(cell[broad])   # broad fallback
        return frozenset()                                       # empty -> fail open
    return resolve(home_state) | resolve(local_state)            # union, deduped by construction
```

### 3.2 Sub-zone resolution: most-specific → broad → empty (Gap 1 + Gap 2)

Per-condition resolution, because the splits are inconsistent across conditions: for each state, try its
named sub-zone key **in that condition's cell**, else the broad-zone cell, else **empty**.

- `SUBZONE_OF_STATE` is authored **from KB §R3's own named sub-zones** (`West_Maharashtra`,
  `West_Gujarat`, `South_TamilNadu`, `South_Kerala`, `East_Bengal`) — a data derivation off existing
  keys, NOT a new invented rule. `ZONE_OF_STATE` is the existing 6-broad-zone map.
- Unmapped state or missing cell → **empty comfort_set → NO positive weather boost that day.** Karnataka
  in rain (no `South_Karnataka`, no plain `South` rain cell) → empty → skip. Central/NE in summer →
  empty → skip. This is the Error-Handling spec §1 "soft signal fails open" + Principle 2 "never
  fabricate to look complete" working correctly — a disclosed coverage gap, not a bug. **Do NOT invent a
  Karnataka fallback or a generic summer hero.** Gaps logged KB-F13 (§9).

### 3.3 Gating: positive branches gated per-season (Gap 4 — resolved B); negatives generic

**Founder decision: B.** All three positive branches gate on their respective §R3 seasonal set —
rain-positive on rain heroes, summer-cooling on summer heroes, winter-warming on winter heroes.

Rationale (systems invariant, stronger than reading §B7's intent): **every authored seasonal comfort
set must have exactly one consumer.** §R3 authored rain, summer, AND winter hero lists. Gating only rain
(the literal-letter reading, "A") would leave the summer and winter sets loaded-but-unread — dead
configuration, which drifts into wrong configuration, and re-perpetuates the exact "generic pan-India"
problem this RFC cures for two of three seasons. B gives each authored set its consumer.

- **Positive branches (all three): NARROW to `(generic weather tag) AND dish.slug in comfort_set`.**
  This is a real behavior change vs today: **fewer** dishes get boosted, not more (only the household's
  regional heroes, not every fried/cooling/warming dish). Expect and document a regression-baseline shift.
- **Negative/demote branches stay GENERIC (ungated):** heatwave `- fried/rich/spicy/heavy`, rain
  `- raw/salad`, cold's richness-relax. The spec ties no regional set to them, and they encode universal
  weather-inappropriateness (fried is heavy in heat regardless of region). The coastal peak-monsoon
  seafood demote keys on a **coastal flag**, not the comfort set — also generic. Unchanged from today.

### 3.4 Fail-closed verify BEFORE implementing (report, don't assume)

Confirm the **entire** derivation chain exists or is the trivial new lookup this RFC adds — no hidden
transformation between arrows:

Q3 (home state) → ZONE_OF_STATE → SUBZONE_OF_STATE → comfort_hero lookup → comfort_set → m_weather
Q4 (local) → region_zone (confirmed present, RFC-KB-001) ─────────────┘

- `ZONE_OF_STATE(Q3)` (home broad zone): VERIFY it is available in θ / trivially derivable. Local zone
  (`region_zone`) is confirmed present (RFC-KB-001). If home-zone-from-Q3 is NOT wired, that is a small
  addition this RFC makes — flag it, don't silently assume it.
- `SUBZONE_OF_STATE`: this is **new work this RFC introduces** (§3.2). Confirm it's built from §R3's own
  keys, not invented.
- If any arrow requires a transformation not covered above, **STOP AND REPORT** before proceeding.

## 4. Token matching (no design problem)

All 37 `comfort_hero` tokens are exact live-catalogue slugs. Membership is a direct `dish.slug in
comfort_set` equality test — no whole-word subset match (RFC-KB-001 §3) is needed, no combo tokens
exist. If a future KB edit introduces a non-slug token, that is a KB content issue surfaced by the
acceptance check below, not handled by silent approximation here.

## 5. Measured impact (against the live catalogue, 2026-07-31)

Non-migrant household per broad zone (home=local); counts = catalogue dishes that get the POSITIVE
weather boost, pre- vs post-RFC:

| Zone | Rain (pre→post) | Heat (pre→post) | Cold (pre→post) |
|---|---|---|---|
| North | 193 → 3 | 112 → 2 | 261 → 5 |
| South | 193 → 4 | 112 → 2 | 261 → 2 |
| East | 193 → 4 | 112 → 0 | 261 → 1 |
| West | 193 → 2 | 112 → 3 | 261 → 0 |
| Central | 193 → 1 | 112 → 0 | 261 → 0 |
| Northeast | 193 → 2 | 112 → 0 | 261 → 0 |
| **Total (18 cells)** | **3396 → 31** | | |

Confirms the "generic pan-India pakora" problem at scale: pre-RFC, any of 193 rainy/fried dishes in
the catalogue got the rain boost for EVERY household regardless of region; post-RFC only the
household's own 1–5 authored regional heroes do. East/Central/Northeast heat and West/Central/
Northeast cold drop to 0 authored heroes for that (condition, zone) — an honest coverage gap (KB-F13),
not an error: those households simply get no positive weather nudge today, same as Karnataka rain and
Central/NE summer called out in §3.2. Negative/demote branches: unaffected (ungated, as designed).
This is a real, large, INTENTIONAL regression — narrower is correct here, not a break.

## 6. Non-goals

- **No D4 blended `region` field** — KB-F12 stays DEFERRED. It is the correct primitive for a future
  *scalar* consumer, not this boolean gate (§3.1). Building it here would require inventing the
  categorical-collapse rule rejected in RFC-KB-001 #026.
- **No weighting or ranking of `comfort_set`** (§3.1 frozen properties).
- **No gating of the negative/demote branches** (§3.3).
- **No fabrication of missing `comfort_hero` cells** — empty → skip; gaps logged KB-F13.
- **No change to `m_prior`** (RFC-KB-001's consumer) or to `community_diet_default` / D6.

## 7. Acceptance criteria

- [ ] `comfort_set` built as `union(resolve(home_state), resolve(local_state))`; UNWEIGHTED, UNRANKED,
      DEDUPLICATED; non-migrant collapses to one set.
- [ ] Migration fixtures pass — **Bengali household in Mumbai** (union membership: gets BOTH khichuri and
      a Maharashtra rain hero) AND **Gujarati household in Chennai** (weather × migration × comfort resolve
      independently across genuinely different climates); a Punjab-in-Punjab household is unchanged.
- [ ] Duplicate-hero check: a hero in both home and local sets (e.g. `poha` in West_Maharashtra and
      West_Gujarat) appears once — union, not concatenation.
- [ ] Sub-zone lookup deterministic and per-condition: named sub-zone → broad zone → empty; unmapped state
      (Karnataka rain) and missing cell (Central/NE summer) resolve to empty → NO positive boost.
- [ ] Positive branches (rain/summer/winter) gate on their respective §R3 set (B); NARROW vs pre-RFC
      baseline (documented expected regression). Negative branches unchanged/generic; coastal seafood
      demote keys on coastal flag, not comfort_set.
- [ ] Full derivation chain (§3.4) verified: `ZONE_OF_STATE(Q3)` available/derivable (or flagged as this
      RFC's addition); `SUBZONE_OF_STATE` built from §R3 keys; no hidden transformation. STOP-and-report
      triggered if any arrow is missing.
- [ ] All 37 comfort_hero tokens match a live catalogue slug (direct equality); a check fails on any
      non-slug token (KB content guard).
- [ ] Config frozen at runtime; determinism holds (10 repeat runs byte-identical).
- [ ] `validate.py`: passes with zero regressions against the pre-RFC green baseline (except the
      documented `m_weather` positive-branch narrowing, updated as an intentional baseline change and
      flagged for review).

## 8. Rollback

Remove the comfort-set gate from `m_weather`'s positive branches (revert to the generic tag-only boost);
`_comfort_set` / `SUBZONE_OF_STATE` become dead code. Negative branches were unchanged, so they need no
revert. No schema / API / config-shape changes (config was already loaded, just unread).

## 9. Follow-up items (not this RFC)

- **KB-F12** — (from RFC-KB-001) build D4's blended `region` θ field as shared *scalar* zone
  infrastructure for future scalar consumers. **Remains DEFERRED** — explicitly NOT the primitive for
  this boolean gate. Own RFC + sign-off (RFC-DERIV-001 pattern).
- **KB-F13** — author the missing `comfort_hero` cells (`summer_heatwave` Central + Northeast) and
  rationalize the inconsistent West/South/East sub-zone splitting across conditions (rain splits, summer
  doesn't, winter splits West). KB-side content change. **Register in `ghar_knowledge_base_v0_2.md`'s
  Future/RFC register**, not only here. Trigger: authoring effort worth it.
- **`SUBZONE_OF_STATE` placement:** if treated as KB structure (an extension of §R1's 6-zone state→zone
  map), add a matching line to the KB doc's register; if a config-level derivation, note it in
  `knowledge_base.yaml`. Founder call on which home it lives in.
