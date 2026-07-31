# Ghar — Execution Roadmap v1  (design → v2)

*Single reference we build against. Design phase is complete (5 frozen/frozen-structure artifacts). This sequences HOW to build, incorporating all execution-review feedback. Architecture is closed; no new design work below.*

## Principles carried into build
- **Config-driven:** every tunable lives in `config/` (extracted from the frozen specs) — never hard-coded. Tuning = editing config, not code.
- **Spec is frozen:** changes are RFCs, not edits. Code conforms to spec; a conformance review checks drift.
- **Safety is a gate:** allergen/Jain/veg-day/fasting/child/elder must pass a separate safety suite before beta.

## Phases

### Phase 1 — Foundation
- [ ] Knowledge refinement (⚑ KB cells, sig curation) — *Founder, parallel*
- [ ] **Configuration Extraction** — all params → `config/` *(this pass)*
- [ ] Ingredient aliases (4) → 100% join
- [ ] DB migrations (reconcile with live DB) · Seed scripts · Validation scripts

### Phase 2 — Engine (v1)
- [ ] Implement pipeline: D1–D7 → filters → BASE → Q15 → pairing → assemble-7 (params loaded from `config/`)
- [ ] Feedback + recommendation-event logging
- [ ] **Operational telemetry** (gen-time, #candidates filtered, score distribution, component contributions, explain-payload timing) — distinct from user feedback
- [ ] **Thin validation slice — 10–15 archetypes** (exercise every branch)

### Phase 3 — Interfaces
- [ ] API layer (onboarding, recommend, feedback, modes, explain)
- [ ] Frontend (Expo/React Native)

### Phase 4 — Validation & safety (pre-launch gates)
- [ ] **Functional validation** ("does it obey the spec?" — Jain/veg-day/weather/fasting deterministic)
- [ ] **Human validation** ("would a human agree?" — the archetype plates read right)
- [ ] Explainability testing (every rec emits a correct "recommended because…")
- [ ] **Performance validation** (latency, D1–D7 time, candidate size, memory, cache-hit)
- [ ] **SAFETY validation** — allergen (incl. hidden-derivative table, PRE-LAUNCH), Jain, veg-day, fasting, child/elder floors

### Phase 5 — Beta → v1 release
- [ ] Beta once quality + safety + stability satisfied → **v1 public release**

### Phase 6 — Post-beta documentation (non-blocking)
- [ ] Integration / Household Intelligence chapter (now reflects the real system)
- [ ] **Implementation Conformance Review** (code vs Spine / D1–D7 / KB / Schema — catch spec drift)

### → RE v2 (needs live data)
- [ ] **Confidence-gated personalization** — S_pref activates behind a confidence gate; κ decays on the *same* confidence curve (coupled, so noisy early behaviour can't dominate)
- [ ] Familiarity→discovery ramp + diversity/exploration (4 axes)
- [ ] Positive pairing affinities + carb-preference learning
- [ ] D7 latent inference activation (fasting/festival prompts)
- [ ] Behaviour-driven KB refinement (decay low-confidence cells) → **v2 release**

*v3 (cohort clustering) intentionally out of scope here.*

## Review status
Design-review cycle is CLOSED. All five artifacts reviewed to freeze/approve. Further ChatGPT reviews are optional; the project's center of gravity is now BUILD.
