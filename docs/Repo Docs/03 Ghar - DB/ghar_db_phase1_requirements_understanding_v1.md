# Ghar RE — Requirements Understanding Document (Phase 1)

*Database-architecture engagement, Phase 1 of 4 (Understand → Gap Analysis → Architecture → Validation). This document is the faithful extraction of requirements from the frozen specifications and research corpus, produced BEFORE any schema design. Nothing here is a design proposal; it is a mirror of what the product requires, written to be validated independently.*

*Self-contained for external review. Version 1. Companion inputs: frozen Core Spine, frozen D1–D7 derivation layer, KB v0.2, execution roadmap, config layer (YAML + CSV), the 810-dish locked catalogue, and the full research conversation trail.*

---

## 0. What Ghar is (one paragraph for a cold reader)

Ghar is a taste-and-indulgence-first Indian **meal recommendation** app (iOS/Android) for urban and semi-urban Indian households. The primary user is the household **meal decider** (25–45), who is often not the cook. Given a household profile and today's context (meal slot, weather, active modes), the engine returns **7 ranked "plates"** to choose from. A plate is normally a **dry hero + liquid hero** pair (e.g. a dry sabzi + a dal), with the carb/staple left as an editable default rather than a scored choice — because Indian households outsource the *variable* choice, not the staple structure. Health is a secondary lens the user can opt into; it is never the engine's default agenda. The engine is a transparent rule engine in v1, designed so that v2 (per-user learning) and v3 (cross-user cohorts) are additive — the same scoring function and the same log schema throughout, only the parameters change.

---

## 1. Business Requirements

- **Product identity:** taste/indulgence first; health is an opt-in lens, never the default (Core Spine Principle 1).
- **Primary persona:** the household meal decider (25–45), frequently not the cook. The product serves the *decision*, not necessarily the execution.
- **Secondary segment (parked):** need-based users (recovery/convalescent, weaning/baby-food).
- **Monetization (downstream, not schema-blocking for v1):** subscriptions, AdMob ads, referral mechanics, plus planned grocery / food-delivery integrations.
- **Team reality:** solo, part-time developer using an agentic coding tool. Operational complexity must stay within what one part-time person can maintain — this is a real design constraint, not a footnote.
- **Versioning is a business rule, not just engineering:** v1 = pure rule-based cold-start (zero user data); v2 = personalization from the user's own history + app analytics; v3 = cohort/segment learning at scale. "v1.5" is explicitly banned. The database must make v2/v3 **additive, never migratory.**
- **Launch target:** MVP first to gather feedback, then scale marketing aggressively if the feedback lands. Ambition ceiling ~1M+ users (HealthifyMe-class).

## 2. Functional Requirements

- **Core output:** 7 ranked plates for a given household + context + meal slot.
- **Plate structure:** (a) dry hero + liquid hero pair, (b) single hero (rich/special dishes alone), or (c) standalone complete dish (biryani, khichdi, pav bhaji…). The carb/support is **not scored** — attached as an editable default after pairing.
- **Live re-ranking:** any change (ad-hoc filter, mode toggle, objective change) re-runs filter → score → pair → assemble and returns a new 7 quickly.
- **Hard filters (run before scoring):** diet (veg / eggetarian / non-veg + meat exclusions), Jain compatibility, allergens (basic explicit-ingredient pass in v1; hidden-derivative table required pre-beta), weaning-age texture/spice floor, fasting-mode (farali) compatibility, optional user-set calorie ceiling (plate-level, opt-in).
- **Modes (user-toggled; not automatic calendar/panchang services):** Fasting, Festival, Veg/Egg, Weather. No automatic religious/observance inference in v1 (deferred to v2, always via a confirmable prompt, never silent).
- **Onboarding:** 15 questions (Q1–Q15) → a derivation layer (D1–D7) expands them into a first-class **Derived Household Profile (θ)** that the scoring engine reads.
- **Personalization hooks (present but inert in v1):** `S_pref` (per-user) and `S_cohort` (per-cohort) sit in the master equation at weight 0 in v1; the schema must not change shape when they activate.
- **Explainability:** every recommendation must emit a correct "recommended because…" traceable to the weights/modules/matches that produced it.
- **Feedback + event logging from day one:** every recommendation logs enough (feature vector + context + per-plate outcome) to serve as v2 training data and v3 clustering substrate without a later migration.
- **Direct catalogue search** (confirmed as a real surface): users search the dish catalogue with the same filter set the engine uses; search history is retained (and is itself a soft signal).

## 3. Non-Functional Requirements

- **Explainability over black-box in v1** — architectural principle (Core Spine Principle 6).
- **Config-driven, immutable runtime:** every tunable lives in versioned config; loaded → validated → **frozen in memory** → run; no live parameter edits. Scoring parameters are therefore config artifacts, not DB rows the engine mutates at request time — though the DB must record *which* config version produced each historical recommendation (audit/explainability).
- **Frozen-spec discipline:** the mathematical spine and D1–D7 are frozen; changes are numbered RFCs, never in-place edits. The scoring *form* (five feature groups, block weights, module structure) is invariant across versions.
- **Low latency for pull and re-rank:** the meal decision must feel instant when a filter is toggled.
- **Safety-critical correctness:** allergen and Jain filtering must be zero-defect; the allergen hidden-derivative table (e.g. hing → wheat) is explicitly pre-launch blocking.
- **Auditability:** each recommendation stampable with `Spine vX · KB vX · Config vX`.
- **Solo-maintainable:** limited moving parts, low migration overhead.

## 4. Recommendation Logic — the master equation

```
score(x|θ) = BASE(x,θ) × GAIN_Q15(x,θ)
           + w_pref   · S_pref(x; user)      [0 in v1, learned v2]
           + w_cohort · S_cohort(x; cohort)  [0 in v1/v2, learned v3]
           − PENALTY(x | chosen set)         [v1: trivial no-duplicate only]
```

- **BASE** = Σ_k W_k · conf_k · m_k(dish, profile, context) — a sum of independently-registrable rule modules (palette, slot, season, signature, age, household, weather, effort). Each module has a fixed signature `(dish, profile, context) → [0,1]` (weather signed [−1,1]). New rule modules are added by registering a module + weight, never by editing existing modules or the equation.
- **GAIN_Q15** = multiplicative, bounded (~0.75–1.30), re-ranks but never filters; decays in authority via κ(confidence) as behavioural evidence accumulates.
- **S_pref / S_cohort** = personalization/cohort hooks; present now, zero until v2/v3.
- **PENALTY** = v1 trivial (no-duplicate guard); variety/recency machinery deferred.
- **Scores are ordinal ranking values, not probabilities** — only relative order within one candidate set matters.

## 5. Mathematical Models / Feature Space

- **φ(x):** dish-intrinsic vector, ~113 dims across five semantic groups — Sensory (taste-intensity, taste, texture, richness, mouthfeel, aroma, thermal), Preparation (cooking method, effort, fermentation), Nutrition (heaviness, calories, protein-proxy), Structure (hero_role, course, dish_category, diet), Identity (cuisine hierarchy, weather-affinity).
- **Ingredient block (ING):** IDF-weighted ingredient vector, `IDF(i) = ln((N+1)/(df_i+1)) + 1`, N = catalogue size, **recomputed whenever the catalogue changes** (a direct data-pipeline requirement — document-frequency must be recomputable from live data).
- **Meal-class distance:** `d(a,b) = Σ_g β_g · δ_g(a,b)`, block-weighted, mixing scalar (mean abs diff), multi-hot (Jaccard), and ingredient (IDF-cosine) distance types. Similarity kernel `sim = exp(−d/τ)`, τ = 0.30.
- **Cuisine distance:** hierarchical/graded (same cuisine → parent → group → broad region → else).
- **Diet distance:** graded 3×3 (veg/egg/non-veg) — used for *similarity only*, never for filtering (filtering is separately hard/binary).

## 6. Scoring Algorithms (detail)

- **BASE weights (v1 defaults):** W_PALETTE 1.00 (anchor), W_SLOT 0.60, W_WEATHER 0.40 (signed), W_EFFORT 0.40, W_AGE 0.35, W_HOUSE 0.35, W_SIG 0.30, W_SEASON 0.25. All `conf_k = 1.0` in v1.
- **m_palette:** D4-blended regional fit; graded cuisine-hierarchy match to home-state vs local palette, scaled by `blend`; experimental-tier dishes get a discovery multiplier `ρ_disc` (near floor in v1).
- **sig(x):** graded 0–1 iconicity, sourced from a curated + auto-draft file (58 curated / high evidence, 744 auto-draft / low evidence — a data-quality split the schema should preserve).
- **Q15 gain table:** 4 objectives (Awesome Taste default, Healthy Living, Into Fitness, Protein Calculator) × 3 functional groups (indulgence, light, protein); gain = `1 + Σ γ·gs_g(x)`.
- **Pairing (S4):** hard gates (not-both-rich, not-same-base via ingredient cosine, cuisine coherence ≤ threshold) + soft compat terms (balance, protein-veg, same-taste penalty); multiplicative plate score `(score_d + score_l) × (1 + λ·compat)`. Standalone dishes bypass pairing.
- **Assemble-7:** sort candidate plates (pairs/singles/standalones) by plate_score; greedy-pick 7 subject to a no-duplicate guard and a discovery-dial cap (≈0 in v1).
- **Support/carb attach:** rule-based (liquid-hero type first, else region) from a fixed set {Roti, Paratha, Poori, Rice}, editable, not scored.

## 7. User Behaviour & Personalization Logic

- **v1:** zero behavioural personalization; identical profiles get identical plates.
- **v2 (planned):** `S_pref` activates behind a confidence gate; a per-user accumulator over tag dimensions updated by liked / disliked / shown-not-tapped signals at different learning rates; scalar preferred-levels via running mean; κ decays on the *same* confidence curve as S_pref rises (coupled, so noisy early behaviour can't dominate).
- **D7 latent inference (v2+, never asked):** evidence-accumulation — single observation ignored, repeated observations accumulate, crossing a threshold triggers a **confirmable prompt** (e.g. "Turn on Fasting Mode?"). Never silent, never directly asked.
- **Ad-hoc filter as signal:** session-temporary by default, logged distinctly from standing filters, candidate for derive-then-confirm promotion after repetition.

## 8. Filtering Logic

- **Hard filters run before scoring, on raw attributes (never on φ/distance):** diet, Jain, allergen (basic pass; hidden-derivative deferred), weaning, fasting-mode (farali), opt-in calorie ceiling (plate-level).
- **Filters remove; scores rank** — a clean, non-negotiable boundary.
- **Veg-day:** substitution philosophy, not blanking — v1 refills from the veg pool; explicit 1:1 substitution is a deferred feature.

## 9. Search / Ranking Logic

- **Ranking** = the full score pipeline, always plate-level, within one already-filtered candidate pool.
- **Search** (confirmed as a real, distinct surface): direct catalogue lookup by text (name / alternate names / description) with the shared filter set; retained history; zero-result searches are valuable catalogue-gap signal.

## 10. Cold-Start Strategy

- v1 **is** the cold-start engine: zero user data, pure rules, leaning on regional/demographic priors (D1–D7 + KB). Principle: "never surprise a cold-start user" — familiar, regionally-true plates first; discovery is earned, not pushed.
- Discovery dial `ρ_disc` starts at floor (~0.05–0.10 max in v1), ramping only in v2 on adventurousness (D3) × feedback confidence × household caps (D5).
- **Cold-Start Calibration (CSC) matrix:** an onboarding-closing 3×5 tap-to-like screen (3 meal slots × 5 dishes = 15). Per slot the 5 are composed as **3 expected-positives + 2 planted-negatives** (engine design, invisible to the user). Tap = like; target ~8–10 taps. Ignored planted-negatives implicitly confirm the negative prediction; tapping a planted-negative surprises the engine and triggers a follow-up probe. These are the first behavioural signals a user produces and must seed S_pref correctly (a "planted-negative that was actually liked" must be distinguishable from a "normal like").

## 11. Future ML Plans (engine roadmap)

- **v2:** per-user learned deltas on the *same* equation — S_pref activation, κ decay, per-module confidence calibration, familiarity→discovery ramp, positive pairing affinities, carb-preference learning.
- **v3:** cohort/segment clustering (`S_cohort`), matures only at user scale.
- **Deferred model upgrades (v2):** learned ingredient embeddings (replacing IDF cosine), within-block tag similarity (crispy↔crunchy), weather thermal inference from sensory features, 4-axis diversity (cuisine/ingredient/method/taste) + role-aware recency decay + exploration policy (a prerequisite for v2 learning — you cannot learn dislikes for dishes never shown).
- **Deferred data dependency:** full nutrition vector (protein/fibre/fat/carbs/sugar/sodium) via a `dish_macro` dataset — not yet sourced; unblocks Protein Calculator and macro-based filtering.

## 12. Future App Roadmap (product roadmap — distinct from the ML roadmap)

*Under-represented in the RE-focused research threads; captured here because the database must anticipate the full app surface even where features ship later.*

- **Deferred product features (design-for now):** ingredient-substitution within a dish; allergen hidden-derivative handling; dish_macro nutrition; premium-tier tagging; a 4th (snack/tea) meal slot; guest mode; need-based modes; festive campaign collections.
- **Business-model features:** subscriptions/entitlements, AdMob, referral mechanics, grocery/food-delivery integration.
- **Operational/internal:** signature-score curation workflow (ongoing, with review state), KB living-data curation, media/asset lifecycle (Cloudinary; multiple images per dish; user photos later).
- **Platform/UX:** multi-user household with roles (suggest/vote → decider finalizes; separate logins, individual tastes, shared household taste); push-notification targeting; user-generated content (possible future social stage).
- **New user-facing surfaces:** direct Search; App Analytics capture; Grocery List; Pantry; Family Voting; Cooking Diary (recipe book).

*(The full 25-feature intake with priorities is in the Appendix.)*

## 13. Analytics Requirements

- **Operational telemetry (distinct from user feedback):** generation time, #candidates filtered per stage, score distribution, per-module contribution, explain-payload timing.
- **Recommendation-event + feedback-event logging from day one** — the substrate for v2 training and v3 clustering.
- **App-analytics event stream (F21):** swipe, dwell time, like/dislike, share, search history — confirmed as feeding the engine via soft signals; likely a separate stream from recommendation-feedback (different volume and consumer).
- **Conformance review capability:** reconstruct "what the engine computed for this rec" after the fact (explainability/audit).

## 14. Performance Expectations

- No numeric target appears in the source documents; established during this engagement as **<300ms p95 for the 7-plate pull, <150ms for live re-rank** ("instant-feeling").
- Config load pattern: load → validate → freeze in memory → run per request; config immutable at runtime (config change = deploy-time event, not a live DB dependency in the scoring path).

## 15. Scale Assumptions

- **Catalogue:** small and bounded — currently 810 dishes, 191 ingredients; realistic ceiling ~5k, 10k maximum. NOT a 500k-row entity.
- **Users/events (the real growth axis):** ambition ~1M+ users. Events accumulate at roughly `users × sessions/day × (≈7 plates + analytics events)` and grow without bound — the engineering-critical tables.
- **IDF recompute:** triggered "on catalogue change" — must be operationally cheap.
- **Signature-score curation:** ongoing (58/810 curated, 744 auto-draft) — a live workflow, not a one-time load.

## 16. Data Lifecycle

- **STABLE vs DYNAMIC θ classification (frozen, D1–D7 §1.3):** STABLE = computed once at onboarding, persisted (home_state, region, diet, is_jain, allergens, age-bands, household structure, income_band, base blend). DYNAMIC = recomputed per session/day (season, weekday, weather, active_modes, calorie_target, time_route, blend_slot, ρ_disc as it ramps, effective Q15 gain as κ decays). A spec-mandated cache-vs-recompute boundary.
- **Provenance metadata is mandatory per derived field (frozen §1.1):** value, confidence, source, kind (explicit/derived/learned), stability (stable/dynamic), version, timestamp.
- **Config/spec versioning:** documents frozen at checkpoints, each with its own Future/RFC register; version stamps attachable to historical recs.
- **KB lifecycle split:** structure frozen (namespaces + metadata standard), population living (regional priors, comfort-hero maps, signature scores, community priors, ingredient normalization) — a continuously-curated dataset distinct from the dish catalogue.

## 17. Future Roadmap (build sequence)

1. **Foundation** — KB refinement, config extraction (done), ingredient aliases, DB migrations/seed/validation.
2. **Engine v1** — pipeline, feedback + recommendation-event logging, operational telemetry, thin validation slice (10–15 archetypes).
3. **Interfaces** — API layer, Expo/React Native frontend.
4. **Validation & safety gates (pre-launch blocking)** — functional, human, explainability, performance, safety (allergen/Jain/veg-day/fasting/child-elder).
5. **Beta → v1 public release.**
6. **Post-beta** — Household Intelligence documentation chapter, implementation conformance review.
7. **v2** — confidence-gated personalization, diversity/exploration, positive pairing learning, D7 activation, KB behavioural refinement.
8. **v3** — cohort clustering (out of near-term scope).

---

## Appendix A — Full feature intake (F01–F25) with founder priorities

*Priority legend: A = build now (schema + feature in v1); A* = feature ships later but schema designed now; B = later, low schema debt; C = maybe/note-only; D = dropped.*

| ID | Feature | Priority | Ships | Changes engine output? |
|---|---|---|---|---|
| F01 | Substitution (dish-variant + ingredient-swap-within-dish) | A* | later | N (variant reframed as metadata; ingredient-sub is dormant link) |
| F02 | Allergen hidden-derivative table | A | v1 | Maybe (substitution path can alter a shown dish) |
| F03 | dish_macro (nutrition vector) | A* | later | Only when user sets a target |
| F04 | Premium-tier tag | C | later | Y (surfacing) |
| F05 | Snack / tea-time 4th meal slot | A | later | Y (adds a slot) |
| F06 | Guest / special-occasion mode | C | later | N (drop like festive) |
| F07 | Need-based modes (recovery/weaning) | C | later | Y (mode-scoped pools) — parked |
| F08 | Seasonal-produce / pricing feeds | D | — | dropped |
| F09 | Festive recommendations (campaign, not calendar) | C | later | Y (curated surfacing) — note only |
| F10 | Subscriptions | C | later | N |
| F11 | AdMob integration | C | later | N |
| F12 | Referral mechanics | C | later | N |
| F13 | Grocery / delivery integration | A* | later | N |
| F14 | Signature-score curation workflow | A | v1 | N |
| F15 | KB living-data curation | A | v1 | N |
| F16 | Media / asset lifecycle | A | v1 | N |
| F17 | Multi-user household + roles | A* | later | N (but keys personalization) |
| F18 | Push notification targeting | A* (add later) | later | N |
| F19 | User-generated content | C | later | N — note only |
| F20 | Search | A | v2 | N (parallel retrieval path) |
| F21 | App Analytics | A | v2 | **Y — soft signal into RE** |
| F22 | Grocery List | A* | v3 | N |
| F23 | Pantry System | A* | v3 | **N — does not feed the engine** |
| F24 | Family Voting | C | v3 | N |
| F25 | Cooking Diary | A* | v3 | **Y — hard signal into RE** |

**Key cross-feature insight:** Grocery (F22), Voting (F24), and Cooking Diary (F25) all hang off one concept absent from the original frozen design — a **household meal-plan / decision record** tracking a dish through states **recommended → selected → cooked**. This backbone is the most important structural addition surfaced by the feature expansion.

---

## Appendix B — Notable tensions/contradictions surfaced (for the validator to scrutinize)

1. **Household vs user identity:** the frozen spec treats θ as a *household* object, but the multi-user feature (F17) needs separate logins and individual tastes. Resolution direction: household-level hard constraints + user-level behaviour/personalization, collapsing to household-only when solo. *(A validator should check this reconciliation holds once personalization activates.)*
2. **Selection-as-cooked in v1:** with no Cooking Diary until v3, the user's *finalized selection* must serve as the primary (soft) behavioural signal in v1–v2. This moves part of the meal-plan backbone forward from v3 to v1 — a non-obvious but important consequence.
3. **Config-in-files vs DB audit:** parameters live in config (frozen runtime), yet every rec must be reconstructable — requiring config-version stamping and (recommended) an in-DB config snapshot.
4. **Variant modeling:** an early "butter chicken → butter paneer variant link" was rejected (paneer is not a chicken variant); the relationship is metadata on independent first-class dishes, not a derivation link.
5. **Scale asymmetry:** the brief's 500k-dish stress test does not reflect the product (bounded ~10k dishes); the true scale axis is users/events (~1M+). Engineering effort should follow the events, not the catalogue.

---

*End of Phase 1 Requirements Understanding. This document intentionally proposes no schema. Phase 2 (Gap Analysis) and its resolution are captured separately; Phase 3 (Architecture) and Phase 4 (Validation) follow.*
