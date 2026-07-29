# RFC-PAIR-001 — Pairing gate: conform to frozen S4 + set coherence strictness deliberately

- **Status:** APPLIED (2026-07-29 — correctness fix (A) + interim `theta_region=0.5` per §3's own
  fallback rule; `validate.py` 37/37. Human quality eval (§4.3) deferred by founder to after the
  prototype is in use — `theta_region` stays a one-line config knob to revisit then. See PKB D-014.)
- **Rev 2** — incorporates external (ChatGPT) review; triage summary at §11.
- **Affects (frozen):** Core Spine §S4 (pairing gates/terms) · `config/pairing_rules.yaml` (`theta_region`, `theta_base`). `config/distance_weights.yaml` `cuisine_hierarchy_distance` is the **source of truth** and is unchanged.
- **Supersedes:** the earlier draft RFC-PAIR-001 (scoped to the `cuisine_dist` tier only).
- **Designed:** RE design thread · **Implemented:** Claude Code · assign canonical ID per `RFCs/REGISTER.md`.

---

## 1. What "pairing" is (the logic this RFC governs)

After each dish is scored, the plate builder forms lunch/dinner plates from four pools — **DRY**, **LIQUID**, **SINGLE** (rich heroes that stand alone), **STANDALONE** (`is_complete_meal`).

```
                       dish scores (per slot)
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                      ▼
   dry × liquid            singles              standalones
   candidate pairs            │                      │
        │                     │                      │
        ▼                     │                      │
  HARD GATES  (conjunctive — ALL must pass)          │   ← standalone/single
   • not both rich            │                      │     BYPASS the gates
   • not same base  (cosine > theta_base)            │     (safety already
   • cuisine coherent (dist ≤ theta_region)          │      enforced upstream)
        │                     │                      │
        ▼                     │                      │
  SOFT COMPAT ∈ [−1,+1]       │                      │
        │                     │                      │
        ▼                     ▼                      ▼
  (s_d + s_l)·(1+λ·compat)  s_single            s_standalone
        │                     │                      │
        └──────────► assemble-7 (ranked) ◄───────────┘
                              │
                              ▼
                 attach carb (roti/rice) — not scored
```

**Hard gates — a pair is formed only if it passes all three (they are conjunctive; evaluation order does not affect the result, only performance):**
- **G_rich — not both rich.** Two rich/creamy heroes overwhelm the plate; the thali logic wants one rich + one lighter. Reject if both carry {buttery, creamy, ghee_rich, coconut_rich}.
- **G_base — not same base.** Two dishes on the same base (two tomato-onion gravies, two coconut, the same dal twice) kill contrast — a poor plate *even within one cuisine*, which is why this gate is independent of cuisine coherence. Reject if `cosine(base-ingredient vectors) > theta_base`.
- **G_cuisine — cuisine coherence.** The plate should read as one household's meal. This gate's job is to **prevent obviously incoherent combinations, not to enforce strict regional authenticity**. Reject if `cuisine_dist(d,l) > theta_region`.
- (*No-two-dry* is automatic — one DRY + one LIQUID by construction.)

**Soft compat ∈ [−1,+1]:** `b_balance·1[one rich/medium & one light] + b_protein·1[pulse/protein liquid & veg dry] − p_sametaste·taste_overlap`. (`b_balance 0.5, b_protein 0.3, p_sametaste 0.2`.)

**Plate score:** pair → `(score_d + score_l) × (1 + lambda_pair·compat)` (`lambda_pair 0.5`); single/standalone → own score. **Standalone dishes bypass the pairing gates only** — all hard filters and safety rules (diet/allergen/Jain/mode) are already enforced upstream, before pairing.

**`cuisine_dist` tiers (frozen `cuisine_hierarchy_distance`):** same_cuisine 0.00 · same_parent 0.25 · same_group 0.50 · same_broad_region 0.75 · else 1.00.

---

## 2. The gap (two problems the prior draft merged)

**(A) Correctness bug.** `pairing.py` hand-rolls `cuisine_dist` instead of reading the frozen table: it scores **same_broad_region as 0.50** (should be 0.75) and **invents an "adjacent zone" tier** not in the spec. The distance is computed dishonestly, so `theta_region` doesn't mean what it says.

**(B) Strictness — a product decision, not a bugfix consequence.** How coherent must a plate be = `theta_region`. The prior draft left it at the frozen **0.5** and, by fixing (A), **silently tightened** the gate: 169/3,074 candidate pairs (5.5%) flip allowed→rejected (e.g. Tandoori Chicken + Mirchi Ka Salan), framed as "correctly rejected." That tightening is a call about plate strictness, not a fact that falls out of (A).

---

## 3. Decision — separate correctness from strictness

**Fix (A) unconditionally.** The distance must read the frozen 5-tier table; remove the invented tier. This is pure correctness and ships regardless of §3's outcome.

**Choose (B) with evidence, not assertion.** `theta_region` is a product-policy value. It is **not pre-locked in this RFC**; it is decided by the small human eval in §4, because behavioural equivalence (pair count staying roughly the same) does **not** demonstrate plate *quality*.

- **Interim value while the eval is pending:** `theta_region = 0.5` (the frozen, conservative, spec-aligned default). There are no live users pre-beta, so there is no status quo to preserve — 0.75 must be *earned*.
- **Design lean (to be confirmed or refuted by the eval):** 0.75. Rationale — the gate's purpose is to block *obviously* incoherent plates, and same-zone/different-group pairs (e.g. Tandoori Chicken + Mirchi Ka Salan, both North) are not obviously incoherent; the BASE palette term already biases both heroes toward the household palette, so the gate is a backstop, not the primary coherence mechanism.
- **Decision rule (§4):** if ≥ 80% of the sampled *surfaceable* same-zone pairs read as natural → set `theta_region = 0.75`; otherwise keep `0.5`.

`theta_region` remains a one-line config knob either way.

---

## 4. Validation & before/after (real full-catalogue numbers, verified 2026-07-29)

**4.1 Pair-level scan** (both thresholds, full 53×58 dry×liquid catalogue = 3,074 candidate pairs):

| | Pairs allowed |
|---|---|
| Today (buggy code) | 640 |
| Fixed code @ θ=0.5 | 471 (**169 flip to rejected**, 0 flip the other way) |
| Fixed code @ θ=0.75 | **640 — the identical set** to today's 640, not just the same count |

Also checked: naively bumping the config to θ=0.75 *without* fixing the code would wrongly balloon
to 1,907 allowed pairs (the invented "adjacent zone" tier compounds with the bug) — confirming (A)
and (B) really are separable problems, not one falling out of the other.

**4.2 Recommendation-impact metric.** 10 households × 3 slots = 30 real `recommend()` calls:
- **θ=0.75: 0/30 changed** — confirms byte-identical output to today.
- **θ=0.5: 3/30 changed (10%)** — a real, modest effect, not a rounding error.

**4.3 Quality eval — DEFERRED by founder decision (2026-07-29).** The 3 real changed
recommendations were surfaced (e.g. UP→Delhi dinner: *Galouti Kebab + Kadhi Badi (Bihari)* →
*Galouti Kebab + Mirchi Ka Salan*) for the founder to judge natural-vs-odd, per §3's decision rule.
Founder chose to defer this eval until after the prototype is in use, rather than judge from a
small offline sample now. Per §3's own fallback ("no live users pre-beta, so there is no status quo
to preserve — 0.75 must be *earned*"), the **interim value θ=0.5 (frozen spec default) ships now**;
`theta_region` remains a one-line config knob to revisit once real usage feedback exists.

---

## 5. Scope

**IN:** (a) `cuisine_dist` reads the frozen `cuisine_hierarchy_distance` (5 tiers, no invented tier); (b) `theta_region` set per §3–§4; (c) `theta_base` (0.6) moved from hardcode → `pairing_rules.yaml`; (d) **verify** the other gates/terms conform to §1 — report drift, do **not** silently fix beyond this RFC.

**OUT:** the full 16-block weighted distance `d(a,b)` (frozen as v2/v3 diversity machinery — building now is over-engineering); the curated dish→dish "pairs well" highlight and carb attach (product/DB layer).

---

## 6. Tests (`validate.py`) — ALL PASS, suite is 37/37
1. `cuisine_dist` returns exactly the frozen 5 tier values; no sixth/invented tier. ✅
2. `theta_base` and `theta_region` read from config, not literals. ✅
3. a pair at dist 0.75 is rejected at `theta_region=0.5`; dist 1.0 always rejected. ✅
4. G_rich rejected; G_base rejected; standalone bypasses the gates (verified by construction — engine only calls `pairing.allowed()` for dry×liquid candidates). ✅
5. `plate_score == (score_d + score_l) * (1 + lambda_pair * compat)`; verified directly. ✅
6. **Config is frozen at load** — mutating `hard_gates` in memory raises `TypeError` (protects load→validate→freeze; a disk-level restart-required test was judged too risky to automate against live config files). ✅
7. **Determinism across 20 repeated runs** — fixed input → byte-identical output (heroes+carb+score). ✅
8. All 26 prior checks stayed green (zero regression). ✅

---

## 7. Files
- `config/pairing_rules.yaml` — `theta_region` (per §3–§4), add `theta_base`.
- `ghar_re/pairing.py` — `cuisine_dist` reads the frozen table; remove invented tier; read `theta_base` from config.
- `ghar_re/validate.py` — §6 checks.
- Frozen registers — Core Spine §S4 note: `theta_region` value set by this RFC (record the eval outcome); `distance_weights.yaml` unchanged (it is the source).
- PKB `06_DECISIONS.md` — entry with the §4 before/after + the eval result.

---

## 8. Rollback
**Only the policy is reversible.** `theta_region` can be flipped 0.75 ↔ 0.5 at any time (one config line). The **correctness fixes are permanent** — the honest distance table and `theta_base`→config are not "rolled back"; they simply make `theta_region` mean what it says.

---

## 9. How this differs from the prior draft
- Treats pairing as the **whole S4 gate** (verifies all gates/terms), not one tier.
- **Separates** the correctness fix from the strictness call, instead of shipping a silent 5.5% tightening.
- Makes `theta_region` an **evidence-gated decision** (§4 eval), not an asserted recommendation.
- **Agrees** with the prior draft on: the distance-table conformance, `theta_base`→config, and 16-block out of scope.

---

## 10. Assumptions to confirm
- The pairing step runs strictly after the hard/safety filters (so standalone-bypass touches only pair formation). Claude Code to confirm against the pipeline order in S4/§S2A.

---

## 11. External-review triage (Rev 2)
**Adopted:** logic-first framing kept; standalone-bypass-clarified (§1); per-gate business rationale (§1); recommendation-impact metric (§4.2); no-hot-reload + determinism×100 tests (§6.6–6.7); rollback wording (§8); gate-purpose reframe replacing the m_palette-primary argument (§3); pipeline diagram (§1); `theta_region` made evidence-gated via a human eval mapped to the Phase-4 gate (§3–§4).
**Corrected in review:** the gates are conjunctive, not ordered ("why G2 before G4" has no output effect); the denominator is 3,074 candidate pairs (5.5%), not "millions" — material, but raw count is still the wrong decision metric, hence §4.2.
