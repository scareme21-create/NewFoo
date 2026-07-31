# Ghar — Cold-Start Calibration Matrix Specification v1  *(FROZEN)*

> **Status: CONTRACT FROZEN · IMPLEMENTATION EVOLVES.** The calibration *mechanics* below —
> the 3×5 structure, cell roles, the safety invariant, the selection constraints, and the
> completion semantics — are **frozen**; changes go through the Future/RFC register at the foot
> of this file, never in-place edits. The *implementation* (the generator, the assembler, the
> UI) evolves with the code. This spec defines WHAT the calibration grid is and what must not
> drift; it references the frozen Core Spine and D1–D7, never restates them. Applied by
> RFC-CALIB-001.

## §0. Purpose & placement
The Final Dish onboarding screen is a **cold-start calibration grid**: it banks gold-standard
tap/not-tap training signal for v2 personalization (`S_pref`, SP-F1). It is **v1-inert** — it
changes no v1 recommendation (`S_pref` is pinned to 0 in the frozen Core Spine). Its sole job is
to generate and label clean training data. This is a **Specification** in the three-tier model
(spec / implementation / operational); it supplies calibration mechanics only, no scoring form.

## §1. The grid — 3 slots × 5 dishes (frozen)
- **3 slots:** breakfast, lunch, dinner.
- **5 dishes per slot = 3 expected-positives + 2 planted-negatives.** 15 dishes total.
- Cell roles are **engine-assigned and invisible to the user** — the UI shows 15 tappable dishes;
  the positive/negative split is never surfaced.
- Interaction is **tap-to-like** (binary). A tapped dish = like; a shown-not-tapped dish = the
  frozen soft-negative signal (§4).

## §2. The safety invariant (frozen — load-bearing)
**Every calibration dish — expected-positive AND planted-negative — MUST pass ALL hard filters
(Core Spine §2A: A1 diet, A2 Jain, A3 allergen, A4 weaning, A5 mode, A6 calorie-if-on) for the
household.** A planted negative is a **taste/palate** miss, **NEVER** a safety, diet, or
constraint exception. Rationale: (1) fail-closed safety — never surface an allergen/off-diet dish
even as a "negative"; (2) signal integrity — a dish rejected because it violates a stated
constraint teaches nothing about taste and corrupts the training row. A planted negative must be
rejectable on palate grounds alone. Selection therefore reads BASE score only on the
post-hard-filter eligible pool; it never bypasses a filter.

## §3. Cell-role definitions & selection constraints (frozen)

### §3.1 Expected-positive (3 per slot)
The engine's own best guesses for the slot: top individual heroes by
`score = BASE × GAIN_Q15` (single heroes, not plates — see §5).
- **Diversity constraint:** at most **one dish per cuisine cluster** among the 3 positives. (Three
  paneer dishes is technically top-3 but teaches "likes paneer" three times — forbidden.)

### §3.2 Planted-negative (2 per slot)
Safety-legal but deliberately poor palate fit, selected from the post-filter eligible pool where
the dish additionally satisfies:
- **Slot-appropriate:** `m_slot(x) > 0` (a plausible dish for the meal, not an absurdity).
- **Recognizability floor:** `sig(x) ≥ sig_floor` AND `scope_tier != experimental`. The negative
  must be a dish the user can *evaluate* (a known icon), so "not tapped" means "recognized and did
  not choose," not "did not recognize." An obscure not-tap is uninterpretable and forbidden.
- **Low palette fit:** low `m_palette` (a known icon from a *different* region — e.g. Masala Dosa
  to a North-veg household).
- **Negative-set diversity:** the 2 negatives probe **different** hypotheses — not both from the
  same region/cuisine cluster.
- **Positive↔negative separation:** each planted-negative is a minimum meal-class distance from
  **every** expected-positive: `d(negative, each positive) ≥ theta_calib_sep`, using the frozen
  Core Spine §1 distance `d(a,b)`. Prevents a near-duplicate negative (positive Paneer vs negative
  Paneer Wrap) that probes an almost-identical hypothesis and yields an ambiguous not-tap.

### §3.3 Determinism (frozen)
Grid generation is **deterministic**: identical (profile + context) → identical 15 dishes and
identical role assignment. A like followed by a refresh must never make a dish disappear or change
role. Consistent with the engine's deterministic contract.

### §3.4 Thresholds are config, not code (frozen boundary)
`sig_floor`, the `m_palette` ceiling for negatives, `theta_calib_sep`, and the per-role counts
(3 / 2) are **named config parameters**, never hard-coded — same discipline as all engine weights.

## §4. Learning tie — this spec GENERATES, it does not DEFINE learning (frozen)
The negative-learning rule is **already frozen** in Core Spine §1 §4:
`calibration shown-not-tapped survivor: a_user -= eta_soft · taghot(x) (eta_soft < eta)`. This spec
does **not** redefine learning — it only decides which dishes are shown and labels them. All shown
dishes (both roles) feed the same frozen shown-not-tapped rule; `cell_role` is banked so v2 *can*
distinguish an unexpected not-tap of a predicted positive (high-value surprise) from a confirmed
not-tap of a planted negative — but whether v2 weights them differently is SP-F1's call, not this
spec's.

## §5. Serving & write path (contract; implementation in RFC-CALIB-001)
- **Generation = a calibration MODE of the recommendation engine**, not a separate endpoint. The
  scoring pipeline (hard filters → BASE → GAIN) is **identical** to normal mode; only the
  **assembler** differs: normal → assemble-7 plates; calibration → the §3 grid of single heroes
  (pairing/assemble-7 **bypassed**). The mode enum is extensible (future preview/debug modes) but
  those are out of scope here.
- **Write path** reuses the existing generic feedback channel (`/v1/feedback` → `signal_event` via
  `db.log_signal`), `event_source='calibration'`; the `payload` carries `cell_role`, `slot`,
  `tapped`, `timestamp`. **Zero backend schema change.**

## §6. Completion semantics (frozen)
- `calibration_completed_at` (`user_profile`, migration 011) is stamped when the user **finishes or
  skips** the calibration screen — an **engagement marker**, NOT a tap-count gate. Calibration is a
  **skippable** screen; onboarding is never blocked on a tap count (short-onboarding principle).
- `tap_count`, per-slot coverage, and completion_ratio are banked as **soft quality/confidence
  signals** for v2 to weight — never hard gates. "≥1 per slot" / "~8–10 taps" are soft UI nudges,
  not blockers.

## §7. v1-inert (frozen frame)
`S_pref = 0` in v1 (Core Spine). This exercise changes no v1 recommendation; success is measured as
**training-data quality + determinism + zero change to live recommend output**, not recommendation
behavior.

## Future / Deferred / RFC Register  *(this document)*
| ID | Tag | Item | Trigger / needs | Status |
|---|---|---|---|---|
| CALIB-F1 | v2 | Follow-up probe on a planted-negative tap ("what drew you to this?") | analytics proves the friction is worth it | DEFERRED |
| CALIB-F2 | later | Engine preview/debug modes (Top-N with scores) reusing the mode seam | a real need | OPEN |
| CALIB-F3 | v2 | Consumer of this data = `S_pref` activation | SP-F1 (Core Spine register) | OPEN |

*Companion to: RE v1.0 Core Spine (FROZEN) §1 §4 / §2A, D1–D7 (FROZEN). Applied by RFC-CALIB-001.*
