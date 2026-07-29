# RFC-PAIR-001 — Correct pairing's `cuisine_dist` to match the frozen hierarchy table

- **Status:** SUPERSEDED by [RFC-PAIR-001.md](RFC-PAIR-001.md) (Rev 2, 2026-07-29) — that version
  correctly separates the pure correctness fix (this draft's actual scope) from the `theta_region`
  strictness value, which is a product decision needing an evidence-based human eval, not something
  that falls out of the bug fix. Kept here for history; do not implement from this file.
- **Author:** Claude Code
- **Date:** 2026-07-29
- **Type:** Spec correction (implementation drifted from an already-frozen rule)
- **Affects:** `ghar_re/pairing.py` (`_cuisine_dist`, `allowed`), `config/pairing_rules.yaml`
- **Related:** Core Spine FROZEN §2 (line ~556, "`cuisine_dist`: the §1 hierarchical cuisine
  distance"), §3.6 `cuisine_hierarchy_distance`, `config/distance_weights.yaml`

---

## 1. Why this RFC exists

The Core Spine explicitly says the pairing hard-gate's `cuisine_dist` **is** the §1 hierarchical
cuisine distance table (`config/distance_weights.yaml`'s `cuisine_hierarchy_distance`: same_cuisine
0.00 / same_parent 0.25 / same_group 0.50 / same_broad_region 0.75 / else 1.00). But
`ghar_re/pairing.py::_cuisine_dist()` never reads that table — it has its own hand-rolled logic
that **conflates "same broad region" with "same cuisine_group"** (both scored 0.50), and invents an
extra "adjacent zone" tier (0.75) the spec doesn't define. Net effect: pairs from a *different*
cuisine_group that merely share a broad zone are incorrectly scored as coherent as same-group pairs,
passing the `theta_region=0.5` gate when the frozen table says they shouldn't (0.75 > 0.5).

Secondary, smaller issue in the same function: `theta_base` (the same-base exclusion threshold,
0.6) is hardcoded directly in `pairing.py` instead of read from config — `config/pairing_rules.yaml`
doesn't even declare it, unlike every other pairing threshold. Zero behavior change to fix (same
value, just relocated), bundled here since it's the same file/function and the same "don't hardcode
what belongs in config" issue.

**Explicitly NOT in scope:** the full 16-block weighted distance `d(a,b)`/`sim(a,b)` (sensory,
identity, ingredient, nutrition, preparation, structure blocks in `distance_weights.yaml`). The
Core Spine itself scopes this as v2/v3 prerequisite machinery — "these all ride on the §1 distance
d(a,b)... no new machinery needed **when they're turned on**" (line 633), referring to the v2
diversity/recency/exploration items, and "v1 ships only the no-duplicate guard" (line 627) for
everything beyond the basic pairing gate. Building the full distance function now would be
over-engineering ahead of v1's actual need — only `cuisine_hierarchy_distance` (one sub-table) is
v1-relevant, for the existing pairing gate.

## 2. Proposed change

Replace `_cuisine_dist`'s hand-rolled tiers with a lookup against
`cfg["distance_weights"]["cuisine_hierarchy_distance"]`:

```python
def _cuisine_dist(a, b, chd):
    if a.state_origin and a.state_origin == b.state_origin: return chd["same_cuisine"]
    if a.parent_cuisine and a.parent_cuisine == b.parent_cuisine: return chd["same_parent"]
    if a.cuisine_group == b.cuisine_group: return chd["same_group"]
    za, zb = R.zone_of_group(a.cuisine_group), R.zone_of_group(b.cuisine_group)
    if za and zb and za == zb: return chd["same_broad_region"]
    return chd["else"]
```

`allowed()` passes `cfg["distance_weights"]["cuisine_hierarchy_distance"]` in; the "adjacent zone"
tier is dropped entirely (not a spec-defined tier — those pairs now correctly fall to `else=1.00`).

`theta_base` is added to `pairing_rules.yaml`'s `hard_gates` (`theta_base: 0.6`, matching the
existing hardcoded value exactly) and read from config instead of the literal `0.6` in
`_base_cosine(d,l) > 0.6`.

## 3. Real, measured impact (full catalogue scan, not a sample)

Across all 53 dry-hero × 58 liquid-hero candidate pairs (3,074 total):

| Direction | Count |
|---|---|
| ALLOWED → REJECTED | **169** (5.5%) |
| REJECTED → ALLOWED | 0 |
| Unchanged | 2,905 |

The change is strictly one-directional — it only *tightens* regional coherence, never loosens it.
Concrete example: **Tandoori Chicken** (north_indian, Punjab) + **Mirchi Ka Salan** (mughlai_nawabi,
Hyderabad) — both zone `North` per the engine's palette-zone map, but different `cuisine_group`.
Today: `cuisine_dist=0.50` → **allowed**. After the fix: `same_broad_region=0.75` → **rejected**
(0.75 > theta_region 0.5). This means some previously-assembled plates that mixed north_indian and
mughlai_nawabi dishes will no longer pair together at the hard-gate stage — they may still each
appear individually (as `single`/`standalone`, or paired with a same-group partner instead).

## 4. Non-goals

- No change to `not_both_rich`, `not_same_base` logic itself (only its threshold's *source*, not its
  math), or `compat()`'s soft terms.
- No change to the full `d(a,b)` distance function — deferred to v2 per §1.

## 5. Acceptance criteria

- [ ] `cuisine_dist` now reads `distance_weights.yaml`; the "adjacent zone" tier is gone.
- [ ] `theta_base` reads `pairing_rules.yaml` (same 0.6 value — zero behavior change for this part).
- [ ] `validate.py`'s existing 26 checks all still pass (none assert an exact allowed/rejected pair
      that this changes — confirmed by the scan above being pairing-internal, not hero-selection).
- [ ] New check: the Tandoori Chicken + Mirchi Ka Salan example flips from allowed to rejected.
- [ ] New check: `ASSEMBLE-7` still returns 7 plates for a representative household post-fix (proves
      the tightened gate doesn't starve the candidate pool).

## 6. Rollback

Revert `_cuisine_dist` to the hand-rolled version; remove `theta_base` from config and hardcode it
back. Purely a threshold-lookup source change — no schema/API impact.
