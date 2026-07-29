# RFC-CADENCE-001 — Wire `non_veg_cadence` (D6) as a soft BASE module `m_cadence`

- **Status:** APPLIED (2026-07-29 — founder sign-off given; `validate.py` 26/26, see PKB D-013)
- **Affects (frozen docs):** Core Spine (new BASE module + weights) · D1–D7 §D6 (new Theta field + label correction)
- **Designed:** RE design thread · **Implemented:** Claude Code
- **Related:** RFC-DERIV-001 (reuses the `blend` it added); `community_priors` data (loaded item 2)
- **Assign canonical ID(s) per `RFCs/REGISTER.md`** — file it against both affected registers, cross-referenced, per convention.

---

## 1. Problem / gap

D6 names `non_veg_cadence` (a **soft** prior, derived from the Q3 community prior) but supplies **no mechanism** — no Theta field, no BASE module, no weight. It is genuinely unbuilt, not mis-defaulted. (The `ans.get("diet","veg")` fallback flagged in the audit is unrelated dead code — a separate hygiene item, not this RFC.)

Secondary: a **label mismatch** — the frozen D6 doc lists four labels `{daily, frequent, weekend, rare}`; the loaded data uses three `{rare_weekend, weekend_frequent, frequent_daily}`.

---

## 2. Scope

**In:** `Theta.non_veg_cadence` (scalar, home/local-blended) · the `m_cadence` BASE module · `W_CADENCE` + `k_weekend` config · the 3-label correction in D6.

**Out (explicit):**
- Q6 meat-*type* filtering — unchanged hard filter (see §8).
- age → cadence — **deferred**, no-op hook only (no grounding data; age's dietary effect lives in D5).
- v2 discovery/exploration + behavioural cadence tuning (see §8).

**Principle honoured:** cadence is a *soft ranking nudge*, never a filter. It only reorders non-veg vs veg **within an already-eligible pool** — it can never remove a dish. Safety (diet/allergen/Jain) is untouched.

---

## 3. Design

### 3.1 Data + label scalar + fallback
`community_priors[state].default_non_veg_cadence ∈ {rare_weekend, weekend_frequent, frequent_daily}`.

Label → scalar `c ∈ [0,1]` (higher = eats non-veg more often):

| label | scalar `c` |
|---|---|
| `rare_weekend` | 0.0 |
| `weekend_frequent` | 0.5 |
| `frequent_daily` | 1.0 |

**Fallback** if a state row is absent: use its zone-level row if present, else neutral `c = 0.5`. (Never error — this is a soft signal.)

### 3.2 Theta field (D6, reuses the D4 `blend` from RFC-DERIV-001)
Populate at `derive_theta()` time, only meaningful for non-veg households (veg/egg/Jain/vegan have non-veg hard-filtered anyway):

```
c_home  = scalar( cadence( Q3.home_state ) )
c_local = scalar( cadence( Q4.current_state ) )
non_veg_cadence = blend · c_home + (1 - blend) · c_local
```

- `blend` is the existing D4 value (non-migrant → `blend = 1.0` → home only; migrant → interpolates home↔local). No new blend logic.
- Store the scalar **plus** the dominant source label for explainability. `confidence = 1.0` (v1).

### 3.3 BASE module `m_cadence` (Core Spine — signed, demotion-only, in [-1, 0])
Registered as a new rule module per the Core Spine's "add a module + its weight" contract; the master equation's form is unchanged.

```
m_cadence(dish, H, ctx):
    if dish.derived_diet != 'non_veg':          # veg AND egg untouched
        return 0.0
    c = H.non_veg_cadence                        # [0,1]
    age_mod = 1.0                                 # DEFERRED no-op hook (no age data yet)
    if ctx.is_weekend:
        return -(1 - c) * k_weekend * age_mod
    else:
        return -(1 - c) * age_mod

BASE += W_CADENCE · conf_cadence · m_cadence      # conf_cadence = 1.0 in v1
```

**Config (new keys in `base_weights.yaml`) — all tunable starting points, not spec-derived:**
- `W_CADENCE = 0.30`  (overall strength; comparable to `W_WEATHER = 0.40`)
- `k_weekend = 0.30`  (weekends demote far less than weekdays)

**What it produces at the three pure labels** (contribution to BASE after `× W_CADENCE`):

| cadence | weekday | weekend |
|---|---|---|
| `frequent_daily` (c=1) | 0.00 | 0.00 |
| `weekend_frequent` (c=0.5) | −0.15 | −0.045 |
| `rare_weekend` (c=0) | −0.30 | −0.09 |

Blended (migrant) households interpolate smoothly between their home and local values.

**Explainability string:** e.g. *"Non-veg ranked lower today — your region typically eats it on weekends."*

> Tuning note: `W_CADENCE = 0.30` is deliberately conservative — a modest nudge, not a filter. If, on eyeballing, non-veg doesn't visibly step back on a veg-leaning weekday, raise `W_CADENCE` (toward ~0.5) before touching anything else. `W_CADENCE = 0` disables the module entirely (see §7).

### 3.4 Label correction (D6 doc)
Replace `{daily, frequent, weekend, rare}` with `{rare_weekend, weekend_frequent, frequent_daily}` and add the §3.1 scalar mapping. RFC entry in the D1–D7 register — not an in-place rewrite of history.

---

## 4. Before / after (real numbers, computed against the live catalogue, 2026-07-29)

| Household | Dish | Day | cadence | `m_cadence` | BASE before | BASE after |
|---|---|---|---|---|---|---|
| (a) home=West Bengal, local=West Bengal | Shorshe Ilish | weekday | 1.000 (`frequent_daily`) | −0.000 | 3.0983 | 3.0983 |
| (a) same | Shorshe Ilish | weekend | 1.000 | −0.000 | 3.2050 | 3.2050 |
| (b) home=Rajasthan, local=Rajasthan | Laal Maas | weekday | 0.000 (`rare_weekend`) | −1.000 | 2.8850 | **2.5850** |
| (b) same | Laal Maas | weekend | 0.000 | −0.300 | 3.0450 | **2.9550** |
| (c) home=West Bengal, local=Gujarat (migrant) | Shorshe Ilish | weekday | 0.730 (blended) | −0.270 | 2.7608 | **2.6798** |
| (c) same | Shorshe Ilish | weekend | 0.730 | −0.081 | 2.8675 | **2.8432** |

Matches the design exactly: (a) a household from a strongly-non-veg region sees ~0 demotion any
day (fish stays fully ranked); (b) a household from a strongly-veg region sees its non-veg dish
demoted hard on a weekday and much less on the weekend; (c) a migrant's cadence (0.73) lands
strictly between the pure home (1.0) and local (0.0, Gujarat is `strongly_veg`) values, and its
demotion is correspondingly intermediate. Veg and egg dishes are unaffected in all three cases
(`m_cadence` returns exactly `0.0` for `dish.diet != "non_veg"`, checked directly).

---

## 5. Tests (added to `validate.py`) — ALL PASS, suite is 26/26
1. **Veg & egg untouched:** `m_cadence == 0` for all cadences/days. ✅
2. **Direction:** `frequent_daily` → 0 both days; `rare_weekend` → weekday (−1.000) strictly more demoted than weekend (−0.300). ✅
3. **Blend interpolation:** a migrant's `non_veg_cadence` (0.27, opposite-direction household) lies strictly between the home (0.0) and local (1.0) pure scalars. ✅
4. **Fallback:** an unmapped state (Ladakh — genuinely absent from the KB's C1 coverage, not invented) → neutral `c = 0.5`, no error. ✅
5. **Determinism:** fixed input → fixed output, verified directly; the existing 20 checks stayed green (zero regression). ✅

---

## 6. Files touched (Claude Code)
- `config/base_weights.yaml` — add `W_CADENCE`, `k_weekend`.
- `ghar_re/profile.py` (`derive_theta`) — populate `non_veg_cadence` (scalar + label), reuse `blend`.
- `ghar_re/scoring.py` — add `m_cadence`, include in the BASE sum + the explain payload.
- `ghar_re/validate.py` — the §5 checks.
- Frozen docs — Core Spine register (module + weights) and D1–D7 §D6 (Theta field + label fix) as **RFC entries**.
- PKB `06_DECISIONS.md` — D-013 with the §4 before/after evidence.

---

## 7. Rollback
Set `W_CADENCE = 0` → `m_cadence` contributes nothing → output **identical** to pre-RFC. A clean off-switch: if the reordering reads wrong in the app, revert with one config value while we retune, no code change.

---

## 8. Related decisions (recorded here, NOT implemented by this RFC)
- **Q6 meat filter (v1):** hard-filter to the selected meats; **if none selected → all meats eligible** (no restriction). Verify/implement in the diet/meat-exclusion filter; it must not filter meat to empty for a non-veg user who skipped Q6.
- **v2 TODO — meat discovery:** exploration surfaces ~10–15% non-preferred meats *within the user's taste theme* (e.g. a spicy fish/mutton for a spice-leaning chicken user), shown as a 3rd/4th option; behaviour then tunes both meat preference and cadence. Ties to the founder's forthcoming Discovery spec (initial-input handling deliberately not frozen now). Maps onto the existing exploration-policy future item.
- **age → cadence:** deferred; no-op hook in §3.3 until grounding data exists.
