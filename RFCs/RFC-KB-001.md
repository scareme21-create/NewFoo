# RFC-KB-001 — Wire `region_slot_prior` (KB §R2) into BASE as the `PRIOR[zone][slot](x)` term

- **Status:** APPLIED (2026-07-30 — all §7 acceptance criteria met, `validate.py` 49/49, zero regressions)
- **Author:** Claude Code (revised via Claude.ai spec review, 2026-07-30; re-applied same day)
- **Date:** 2026-07-30
- **Type:** new BASE module (frozen-layer addition, per Core Spine's registration contract)
- **Affects:** `ghar_re/scoring.py` (new `m_prior`, wired into `base_score`)
- **Related:** Core Spine FROZEN §B8/§B9 (line 288, 350-366), KB v0.2 §R2, `config/knowledge_base.yaml`
  (built under D-011 / item 2 of the 2026-07-29 audit — loaded/validated but never consumed until now)

---

## 1. Why this RFC exists

The frozen Core Spine defines BASE as `Σ W_k · m_k(x)` **plus** an authored term with no separate
weight: `+ PRIOR[zone][slot](x)` (line 288) — "a compact, hand-authorable table keyed by broad zone
x slot, returning small boosts on dish attributes... NOT per-dish weights — boosts on attributes the
dishes already carry" (§B8). `config/knowledge_base.yaml`'s `region_slot_prior` section already
transcribes the frozen KB's §R2 cell values (D-011), but no scoring code read it — flagged as item 6
on the 2026-07-29 audit's pending list. This RFC builds that consumer.

## 2. The real gap the frozen spec doesn't resolve: token matching

`region_slot_prior` boosts are keyed by tokens (`paratha`, `idli`, `roti_sabzi_dal`, ...). The spec
says the future consumer "matches against a dish's name/category/tags" but gives no algorithm.
Checked against the live 810-dish catalogue: **about half the tokens are a single dish name** (`poha`
-> Poha, `idli` -> Idli); **the other half describe a meal eaten together** (`roti_sabzi_dal`,
`varan_bhaat`, `dal_bafla`, `rice_macher_jhol`, ...) with no single matching dish in the catalogue —
confirmed founder-side: **the catalogue predates this KB structure**, so no "this dish is a
roti/sabzi/dal component" tag exists to match on instead.

**Founder decision:** don't approximate the combo tokens via `dish_category` (would guess at intent
the spec never stated) — leave them inert until a real meal-structure tag exists, tracked as a future
item (KB-F11, §9), not silently invented now.

## 3. Design: whole-word subset match (no combo skip-list needed)

```python
def _tok(s): return frozenset(re.split(r"[-_]", s))

def m_prior(dish, th, region_slot_prior):
    cell = region_slot_prior.get(th.slot, {}).get(th.region_zone)
    ...
    for token, boost in boosts.items():
        ...
        if _tok(token) <= _tok(dish.slug):   # token's words all present in the dish's slug
            total += boost
```
A token matches a dish when **all of the token's words** appear in the dish's slug (split on `-`/`_`,
whole-word — not a raw substring check, which would wrongly match `chila` inside `chicken_enchilada`).
This single rule does the founder's "skip the combo tokens" job **by construction**: no single dish's
slug contains all of `roti`+`sabzi`+`dal`, so those tokens always resolve to 0 real matches — no
hand-maintained skip-list required, and it stays correct if the catalogue later gains a dish that
legitimately matches.

**No separate weight.** The frozen formula adds `PRIOR[zone][slot](x)` directly (line 288) — unlike
every other BASE term, there's no `W_PRIOR` in Core Spine §B9's weight table. `knowledge_base.yaml`'s
boost magnitudes (+0.2 to +0.5) are already scaled to sit alongside `W_SLOT=0.60`, `W_SIG=0.30`, etc.
— confirmed no new `base_weights.yaml` key was added.

### 3.1 Ratification: name-token matching diverges from §B8's "attributes, not per-dish" — accepted for v1

Core Spine §B8 specifies PRIOR as boosts on *attributes the dish already carries*
(dish_category / hero_role / cuisine / comfort_heroes) and states explicitly it is
"NOT per-dish weights." The authored data this consumer reads (KB §R2, transcribed
into knowledge_base.yaml) is however keyed by NAME TOKENS (idli, dosa, poha); for
singleton tokens the whole-word subset match against dish.slug is therefore
functionally a per-dish name boost — the exact thing §B8 says PRIOR is not.

Decision (founder): this divergence is accepted for v1 as a data-shape reality, not
a mechanism error — the consumer must match the data as authored, and §R2 is authored
by name. The name-token match is ratified as the v1 mechanism. The correct long-term
fix is to re-key §R2 to true attributes (attribute-based matching per §B8), which also
dissolves the combo-token inert cells (§2) and the bare-common-word cross-region
over-match shown in §5 (East-lunch `dal` boosting North Dal Makhani). That is a KB-side
change, tracked as KB-F11 — not done here. This RFC records the contradiction rather
than leaving §B8's "not per-dish" line silently violated.

### 3.2 Zone field — verify against θ and m_weather before implementing (fail-closed)

This module keys on a household zone. Two things must be confirmed against the actual
code, not assumed, before re-implementation:

1. Field provenance. Frozen D4 emits `region = zone(Q4) blended with zone(Q3)`; the θ
   contract (D1–D7 §1.2) does not name a bare `region_zone` field. VERIFY th.region_zone
   is a real, D4-derived field with spec basis. If it was introduced in code without a
   spec source, STOP AND REPORT — do not proceed on an invented θ field.

2. Zone semantics — home vs local — must be a documented, justified choice. §B7 says
   m_weather resolves to the household's "OWN" regional comfort hero, which is ambiguous
   (home or current). The prior version of this RFC asserted m_prior uses local zone
   "same as m_weather" — that must be VERIFIED against what m_weather actually keys on in
   code, and both modules must agree. Design tension to resolve, not skip: D4's retain/adopt
   rule says a migrant RETAINS breakfast and the dal-rice-roti structure (home-leaning),
   which is exactly what region_slot_prior encodes — so "local" is not automatically correct
   here even though it may be what weather does. Required: verify m_weather's actual zone,
   set m_prior's zone to match it, and record the choice in this section with a one-line
   justification tied to D4 (not merely "same as weather"). If m_weather keys on
   home/blended zone, m_prior follows.

**Verified (2026-07-30):** `m_weather` uses NO zone at all today — read `ghar_re/scoring.py`
directly; it's a generic weather-affinity/richness stub with zero regional resolution, so the
prior RFC's "matches m_weather" claim was false — there was nothing to match. `th.region_zone`
IS a real, non-invented field (`ghar_re/profile.py`), already legitimately consumed by
`m_palette`'s local term and by `engine.py`'s S4 carb-attach (`_default_carb`: South/East→rice,
else roti) — but it is the pure LOCAL zone (`zone_of_state(current_state)`), not D4's spec'd
blended `region` (D1-D7 §4, line 142: `region = zone(Q4) blended with zone(Q3) by blend`), which
has never been implemented anywhere in code — there is no consumer of a true blended-region value
today. Building it now would mean inventing the categorical tie-break rule the spec doesn't give
(blend is continuous; zone is not) — a mechanism decision, not a lookup.

**Founder decision:** use the existing `region_zone` (local) now — no new engine field. Building
the real D4-blended `region` is deferred to its own future RFC, alongside the `comfort_hero`/
`m_weather` consumer (audit item 6's other half), tracked as **KB-F12** (§9) since both would be
its first real consumers. `m_prior`'s docstring (`ghar_re/scoring.py`) records this as a pragmatic
v1 choice, not a spec-faithful one.

## 4. `usage_tags` gating (the second founder decision)

Each boost carries tags (`Daily`/`Weekend`/`Festival`/`Comfort`/`Recovery`/`Weather`).
**Founder decision:** gate only `Weekend` (using the `is_weekend` context RFC-CADENCE-001 already
added) — a token tagged `Weekend` (and not also `Daily`) only applies when `th.is_weekend == True`.
Every other tag stays **descriptive-only** in v1 (applies unconditionally), same treatment
`negative_priors` got under D-011. Conditional gating for the remaining tags is deferred (KB-F10, §9).

### 4.1 Config tag vocabulary must be faithful to KB §R2 (drift fix — resolved: normalize)

KB §R2 defines the canonical usage_tags set as {Daily, Weekend, Festival, Weather,
Comfort, Recovery}. The transcribed knowledge_base.yaml currently carries ad-hoc tags
outside this set (e.g. `Weather_summer`). Per the one-authoritative-home rule and
config/README.md (config is an artifact DERIVED FROM the frozen KB, never a divergent
source), the config's tag vocabulary must be a subset of the canonical KB §R2 set.

Decision (founder): resolve by NORMALIZING each non-canonical tag to its canonical
parent in knowledge_base.yaml (`Weather_summer` -> `Weather`, and any other stray tag ->
its §R2 parent). All non-`Weekend` tags are descriptive-only/inert in v1, so this is
functionally zero-impact on scoring and fully reversible; it touches only the config,
not the frozen KB. Do NOT leave the config carrying tags its frozen source lacks, and
do NOT promote the finer tags into the frozen KB in this RFC (that path was considered
and rejected for v1 — no near-term consumer needs the granularity).

## 5. Real, measured impact against the live catalogue

Direct module output (not hypothetical):

| Dish | Context | `m_prior` |
|---|---|---|
| Idli | South, breakfast | **+0.5** (frozen `idli` boost) |
| Masala Dosa | South, breakfast | **+0.5** |
| Upma | South, breakfast | **+0.3** |
| Idli | North, breakfast (wrong zone) | 0.0 |
| Idli | South, lunch (wrong slot) | 0.0 |
| Dal Makhani | Punjab household, North, lunch | **0.0** — North lunch's only two boost tokens
  (`roti_sabzi_dal`, `rajma_chole_chawal`) are combo-only; no real dish matches, by construction |
| Dal Makhani | Bengali household, East, lunch | **+0.3** (`dal`, a real single-word token) — note:
  this is the bare-common-word cross-region over-match called out in §3.1; latent today, KB-F11 fixes it |
| Misal Pav | Maharashtra, breakfast | 0.0 — the KB seed's `misal: {usage_tags:[Weekend]}` override
  carries **no boost magnitude at all** (a content gap in the frozen KB seed table itself, faithfully
  transcribed, not fabricated by this code) |

**Full end-to-end `recommend()` impact** (30+ household x slot x weekend combos, real catalogue):
**12/36 changed output** (heroes and/or support_carb) — breakfast changed for all 5 sampled zones
(North/South/West/Central all have real single-dish breakfast tokens); lunch only changed for the
South household (via `poriyal`/`curd_rice`) — North/West/Central lunch cells are currently combo-token-
only and stayed byte-identical, as expected from §2's finding. Dinner and the East-lunch `dal` case
did not change final output in this sample (the +0.3 nudge didn't cross a rank boundary) — a real,
not-yet-observed-here effect, same caveat RFC-PAIR-001 noted for its 0.75 tier.

**Known limitation, disclosed not hidden:** 5 of the 15 zone x slot cells (North-lunch, West-lunch,
Central-lunch, South-dinner, East-dinner) resolve to **zero boost for every dish today** — both their
boost tokens are combo-only per §2. This is a real, current gap in the KB seed's coverage against the
live catalogue, not a bug in this consumer. Net v1 effect of PRIOR concentrates in breakfast
(+ South-lunch, partial East-lunch); lunch/dinner regional priors are largely dormant until KB-F11.

## 6. Non-goals

- No change to `m_weather` / `comfort_hero` (KB §R3) — separate consumer, separate RFC (audit item 6's
  other half). (This RFC only READS m_weather's zone choice to stay consistent, per §3.2 — it does not
  modify it.)
- No change to `community_diet_default` (KB §C1) / D6 — separate, already reframed as
  RFC-CADENCE-001's scope.
- No structural "meal-combo" tag added to the catalogue — that's the founder's call, deferred (KB-F11).
- No conditional gating added for `Festival`/`Comfort`/`Recovery`/`Weather` tags (KB-F10).
- No re-keying of §R2 to attributes in this RFC (KB-F11).

## 7. Acceptance criteria

- [x] Real single-word/compound tokens with a defined boost value (`idli`, `dosa`, `upma`, `dal`,
      `poha`, `khichdi`, `thalipeeth`, `pongal`, `curd_rice`, `poriyal`, `chila`, `bread_omelette`,
      `jalebi_poha`, `ven_pongal`) resolve against the correct dishes, zone, and slot. Tokens that
      match a real dish but carry no boost value in the KB seed (`misal`, `rajma`) correctly resolve
      to 0 — a KB content gap, not silently defaulted.
- [x] Combo tokens resolve to 0 for every dish, by construction (no skip-list maintenance needed).
- [x] `Weekend` gating verified with a synthetic cell (the live KB has no real dish that pairs a
      Weekend-only tag with a defined boost magnitude yet — disclosed, not glossed over).
- [x] `base_score` exposes the new `prior` module unweighted, matching `m_prior` directly.
- [x] Config stays frozen at runtime; determinism holds (10 repeat runs, byte-identical).
- [x] §3.1 records the name-token-vs-§B8 divergence as an accepted v1 decision; logged as KB-F11.
- [x] th.region_zone confirmed as a real, non-invented field (used elsewhere in engine.py/scoring.py)
      but NOT D4's spec'd blended `region` (line 142), which is unimplemented anywhere in code —
      not a silent STOP condition, a disclosed gap. Founder decided (§3.2): use `region_zone` (local)
      now; building the true blended field is deferred (KB-F12). Justification recorded in §3.2.
- [x] Every usage_tags value in knowledge_base.yaml region_slot_prior is a member of KB §R2's
      canonical set {Daily, Weekend, Festival, Weather, Comfort, Recovery}; `Weather_summer`
      normalized to `Weather` (the only stray tag found); `ghar_re/config.py::_validate()` now
      asserts this per zone/slot cell (fails loud on any non-canonical tag).
- [x] `validate.py`: 37 -> 49/49, zero regressions against the pre-RFC green baseline.

## 8. Rollback

Remove the `parts["prior"] = m_prior(...)` line from `base_score`; `m_prior`/`_tok` become dead code.
The §4.1 config tag normalization is independent and stays (it is a faithfulness fix, not part of the
scoring wiring). No schema/API/config-shape changes.

## 9. Follow-up items (not this RFC)

- **KB-F10** — gate `Festival`/`Comfort`/`Recovery`/`Weather` tags once a context signal exists
  (festival calendar, weather-condition detail beyond hot/rain/cold) — founder: "v2 or v3."
- **KB-F11** — re-key KB §R2 region_slot_prior from name tokens to true dish attributes
  (dish_category / hero_role / cuisine) so PRIOR matching is attribute-based per §B8, dissolving both
  the combo-token inert cells (§2) and the bare-common-word cross-region over-match (§3.1/§5). KB-side
  spec change (own RFC against KB §R2). Founder: when the meal-structure tag / authoring effort is
  worth it. **Register this line in `ghar_knowledge_base_v0_2.md`'s Future/RFC register**, not only here.
- `comfort_hero` (KB §R3) consumer — audit item 6's other half, own RFC.
- **KB-F12** — build D4's spec'd blended `region` field (D1-D7 §4 line 142: `zone(Q4) blended with
  zone(Q3) by blend`), including a concrete tie-break rule for the categorical blend (spec doesn't
  give one). Nothing consumes a true blended-region value today — `m_prior` uses local `region_zone`
  (§3.2, pragmatic v1 choice) and `m_weather` uses no zone at all. First real consumers would likely
  be this module and the `comfort_hero` work above — natural to do together. Founder: own RFC.
