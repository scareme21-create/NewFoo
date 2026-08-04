# 06 — Implementation Decisions

Concise records of significant implementation decisions and their reasoning.
Not a spec; link to `Code/RFCs/` for spec-level changes. See `00_PKB_GUIDE.md`.

---

## D-001 — Allergen option tokens must match the *live* `allergen` table slugs (not the 031 migration)

**Date:** 2026-07-24 · **Area:** onboarding Screen 4 (allergies), engine A3 filter · **Status:** resolved

**Problem.** The onboarding allergy chips must send tokens that resolve to allergen
ids (`db.resolve_allergen_ids` → `select slug,id from allergen`). Two sources in
the repo disagreed on the peanut slug:
- `05-1 Production Migration/ghar_migrations/031_seed_reference.sql` inserts
  **`peanut`** (singular).
- The catalogue/ingredient data and the engine's own tests use **`peanuts`**
  (plural): `ingredients_v5.csv` `allergen_type` values, and `ghar_re/validate.py`
  (`AL["peanuts"]`) + `run_archetypes.py`, which pass validation green.

**Why the mismatch is dangerous.** Allergens are a fail-closed safety filter. If the
UI sends a slug the live table doesn't have, `resolve_allergen_ids` yields no id,
the allergen silently isn't excluded, and an unsafe dish can reach the user.

**Decision.** The **live `allergen` table is authoritative**, and it is seeded by
`05-2 Seeding Data/seed_ghar.py` **from the ingredient `allergen_type` vocabulary**
in `ingredients_v5.csv` — NOT from the 031 migration. That vocabulary's distinct
tokens are:

```
dairy, egg_allergen, fish, gluten, mustard, peanuts, sesame, shellfish, soy, tree_nuts
```

So the canonical slug is **`peanuts`** (plural). The 031 `peanut` row is an orphan
the catalogue never references. Migrations are immutable, so 031 is left as-is.
Screen 4 stores `peanuts` (and dairy/gluten/soy/sesame/shellfish, all of which match).

**Watch out for (the general rule).** Whenever a UI adds or renames an option that
becomes an engine token (allergens, diet, meat, state→zone, cuisine), the token
must match the **seed source of the live table**, verified against
`ingredients_v5.csv` / `tags_v4.csv` / `reference.py` — a hardcoded migration seed
can be stale. For allergens specifically, confirm against the live `allergen`
table before shipping.

**Related open item.** Free-text allergies entered via the Screen 4 "Others" box are
COLLECT-ONLY: the engine filters only the tokens above, so typed allergies are NOT
enforced in v1. Pre-launch: map common free-text to tokens, or warn the user.
Files: `foofoo/src/app/onboarding/step-4.tsx`, `ghar_api/app/db.py`,
`ghar_re/filters.py`.

---

## D-002 — Async-safe logging via QueueHandler → QueueListener

**Date:** 2026-07-24 · **Area:** `ghar_logging` · **Status:** implemented

Blocking file I/O on FastAPI's async request path would stall the event loop. So
records pass through a `QueueHandler` on the **emitting** side (which also captures
the request-id contextvar in the request's own context — a listener thread would
lose it), and a background `QueueListener` owns the file + console handlers.
Simpler than the naïve "attach a file handler directly." (Logging spec §9.)

## D-003 — Package named `ghar_logging`, not `logging`

**Date:** 2026-07-24 · **Area:** package layout · **Status:** implemented

A top-level `logging/` package shadows Python's standard-library `logging` module
and causes confusing import failures. Named `ghar_logging/` to match the existing
`ghar_api/` / `ghar_re/` convention. (Logging spec §8.)

## D-004 — Recommendation logged at the API boundary, not inside the engine

**Date:** 2026-07-24 · **Area:** logging × frozen engine · **Status:** implemented

The v1 engine is frozen and deterministic; logging must be a pure side effect
(spec §0). So the §10 RECOMMENDATION events are emitted from the recommend
*endpoint* using the engine's return values, leaving `ghar_re` untouched
(`validate.py` stays 16/16). Consequence: the per-hard-filter removal breakdown the
spec lists isn't available (the engine returns only a total `filtered_out`) —
adding it needs an additive, RFC-tracked change inside `ghar_re/engine.py`.

## D-005 — Correctness over completeness is a first-class principle

**Date:** 2026-07-24 · **Area:** resilience · **Status:** implemented

The engine returns fewer than 7 (or 0) plates rather than relax a safety filter or
fabricate a default; an empty/thin pool is a handled 200 under-fill (REC001), not an
error. Safety fails CLOSED (a per-dish eval error excludes the dish; a safety-subsystem
failure refuses the request, 503); soft signals fail OPEN (degrade, still return). This
governs the whole error framework (Resilience spec §1/§2) — encoded in the exception
hierarchy (EmptyCandidatePoolError=200, SafetyUnavailableError=503) and the handlers.

## D-006 — Circuit breakers deferred; the degrade path is the seam

**Date:** 2026-07-24 · **Area:** resilience · **Status:** deferred (ERR-F1)

For a solo v1 at low traffic, per-external-call timeout + degrade is sufficient; a
circuit-breaker state machine is not built now. External-call handling stays in one
place per service so a breaker can wrap it later without touching call sites. Retry is a
hand-rolled stdlib util (no `tenacity`) — revisit if it proves insufficient (ERR-F4).

## D-007 — Final Dish: Style 1 (grid) chosen; Style 2 (swipe) finalized but not used

**Date:** 2026-07-25 · **Area:** onboarding Final Dish Selection · **Status:** finalized

Two UI treatments of the onboarding-closing Final Dish screen were built and compared
on-device: **Style 1** — a 3×5 grid, multi tap-to-like, at least one per meal
(`foofoo/src/app/onboarding/final-dish.tsx`); **Style 2** — a swipe deck, Like/Dislike one
card at a time (`foofoo/src/app/onboarding/final-dish-style2.tsx`).

**Decision.** **Style 1 (grid) is the chosen design.** The flow is Screen 5 → intro
("curating", `final-dish-intro.tsx`) → Final Dish grid → Plan. **Style 2 is finalized but
NOT USED** — retained in the repo for reference and fully **delinked** (no route navigates
to it; a STATUS banner marks the file). Nothing was deleted. To revive Style 2, re-wire the
intro to point at it. If Style 2 stays unused through launch prep, revisit whether to remove.

Open follow-up: the grid's like-signal still needs reconciling with the frozen CSC
calibration (planted positives/negatives) during backend integration — tracked separately.

## D-008 — `wants_discovery` persists in `user_profile.onboarding_raw` (no dedicated column)

**Date:** 2026-07-28 · **Area:** onboarding persistence, discovery (v2) · **Status:** verified

The onboarding "To discover" option sets a collect-only `wants_discovery: true` in the
profile (`toProfilePayload`). It needs no new column or endpoint change: `OnboardingRequest.
profile` is `Dict[str,Any]`, `normalize_onboarding` starts from `dict(payload)` (never drops
it), and `upsert_user_and_profile` stores the whole normalized dict as `onboarding_raw`
(jsonb). Verified end-to-end (`onboarding_raw->'wants_discovery' == true` after submit).

**For the future consumer (v2 post-gate discovery trigger):** read it from
`user_profile.onboarding_raw->>'wants_discovery'`. It is engine-inert in v1 (v1 discovery is
gated — assemble-7 `disc_cap` floors to 0). A dedicated column is deliberately NOT added for
a collect-only flag; promote it to a column only if query patterns require it.

## D-009 — Dish images: backend surfaces the Cloudinary public_id, the client builds the URL

**Date:** 2026-07-28 · **Area:** recommend → Plan display, images · **Status:** LIVE (cloud name `dylo8xspn`)

Each `/v1/recommend` Plate now carries `image_public_id` — the primary hero's Cloudinary hero
public_id (e.g. `ghar/dishes/butter-chicken/hero`). It is loaded once at startup into
`db.REF["dish_image"]` (dish id → public_id) from the `media_asset` table (`owner_type='dish'`,
`kind='hero'`), so the **frozen** `ghar_re/` engine and its `Dish` model are untouched — this
stays entirely in the API layer, matching the rest of the client↔engine wiring.

**Why public_id, not a full URL:** the client (`lib/images.ts::dishImageUrl`) builds the
delivery URL with per-tile transforms (`c_fill,g_auto,f_auto,q_auto,dpr_2` + width/height), so
the Plan card (84×84) and the option cards request appropriately sized, format-optimised images
rather than one fixed URL — better on mobile bandwidth. The backend stays display-agnostic.

**Fail-soft (an image is never load-bearing):** `image_public_id` is `None` when a dish has no
`media_asset` row or the DB is absent (dev/inline mode); the client returns `null` and shows the
existing muted placeholder tile. Likes/swaps never depend on the image.

**Data reconciliation (done 2026-07-28):** the seed only wrote a *naming convention*
`ghar/dishes/<slug>/hero` into media_asset — it never uploaded images or recorded real
public_ids. The actual uploads use `<snake_case_name>_hero_<NN>_<random>` (root, no folder;
the `_random` suffix is unguessable). `scripts/reconcile_dish_images.py` lists the real images
via the Cloudinary Admin API, matches them to dishes by normalized name, and backfills
`media_asset.cloudinary_public_id` + `url`. Result: **810/810 dishes matched** (5 via an explicit
alias map for spelling/punctuation variants). `CLOUDINARY_CLOUD_NAME` is set to
`dylo8xspn`; a sample delivery URL with the app's transforms returns HTTP 200. Images are live on
the Plan page.

**`Hyderabadi Biryani (Veg) → veg_biryani` — founder-confirmed 2026-07-31 (was a best-guess):** no
dedicated Hyderabadi-veg photo exists; the generic veg_biryani hero is the permanent mapping, not
a placeholder awaiting a fix. No DB change needed (already applied in `media_asset` since the first
reconcile run); no Cloudinary asset rename needed either — the alias map handles the name mismatch
regardless of the underlying public_id's literal name, so this is closed as-is.

**Final Dish (onboarding) — interim visual pass:** the grid now loads real, profile-fit dishes +
Cloudinary images from `/v1/recommend` (one call per slot, inline profile since onboarding isn't
persisted until Finish; falls back to a placeholder grid if the API is unreachable). This is
**visual only** — likes are NOT posted. The frozen cold-start *calibration* design (per slot: 3
expected-positives + 2 planted-negatives with `cell_role`; `ghar_db_phase2_FINAL_v1.md:54`) is a
separate RFC: its selection algorithm is unspecified ("engine design, invisible") and unbuilt, and
calibration is deliberately **v1-inert** (spine `S_pref=0`; it seeds v2). So we do not fake
calibration events from this screen. `getRecommendation` gained an optional inline-`profile` arg
for this pre-persistence call.

## D-010 — RFC-ERR-001 applied: per-dish filter errors fail closed, not open

**Date:** 2026-07-29 · **Area:** `ghar_re/engine.py` filter loop, resilience · **Status:** applied

The filter loop in `engine.recommend()` called `filt.pass_filters(d, th)` unguarded — a malformed
dish or unexpected error there would bubble as a raw 500 for the whole request (fail *open*),
contradicting the Resilience Spec §1 ("safety fails closed": a per-dish safety-eval error must
exclude that dish and continue, not abort the request). Founder-approved via `RFC-ERR-001`
(now APPLIED, see `RFCs/REGISTER.md`).

**Change:** wrapped the per-dish `pass_filters` call in try/except; on any exception the dish is
counted into `filtered_out` and the loop continues, exactly like a normal filter rejection. Purely
additive on the error path — `SafetyFilterError`/`SafetyUnavailableError` and the startup
safety-reference check already existed (`ghar_errors/`, `ghar_api/app/main.py:66`); this closed the
one remaining unguarded call site.

**Verification:** `ghar_re/validate.py`'s 16 existing deterministic checks stayed byte-for-byte
green (proves zero behavioural change for well-formed data), plus one new negative check —
a synthetic dish with a corrupted `allergens` field (simulating a NULL cache) is excluded and the
request still returns 7 plates rather than crashing. Suite is now 17/17.

## D-011 — Knowledge Base content moves to `config/knowledge_base.yaml`, not the empty `kb_*` DB tables

**Date:** 2026-07-29 · **Area:** KB sourcing, `ghar_re/config.py` · **Status:** loaded, not yet consumed

An audit (2026-07-29) found the frozen KB architecture (§R2/§R3/§C1/§N1 in
`ghar_knowledge_base_v0_2.md`) was never actually wired to the engine: 4 of 5 `kb_*` DB tables were
empty (0 rows) and the engine only ever read a hand-hardcoded Python mirror (`ghar_re/reference.py`,
zone map + season logic only — no region×slot boosts, comfort-hero, community-diet, or negative
priors). Founder decision: **the DB tables are not the future home for this data.** New KB content
goes in `config/knowledge_base.yaml`, following the exact same load→validate→freeze pattern as the
other 7 YAMLs (`ghar_re/config.py`) — consistent with CLAUDE.md's rule that business rules live in
config, not hardcoded in Python or scattered across DB tables the engine doesn't query.

**What was added:** `region_slot_prior` (§R2, boost tokens per zone×slot), `comfort_hero` (§R3,
weather×zone → dish slugs), `community_diet_default` (§C1, state → non_veg cadence lean), and
`negative_priors` (§N1, documents what `pairing.py`'s existing hardcoded S4 guardrails already
enforce — does not newly activate anything; two rows are explicitly flagged `v2_only: true` and
must stay inert until logged per-user history exists).

**Comfort-hero dish resolution (§R3) is NOT a Cloudinary-style recurring reconciliation.** The spec
lists dish names in prose; each was checked once against the live 810-dish catalogue by name/slug
match. Names with no real catalogue match were dropped rather than guessed at — e.g. "aam panna",
"gond laddu", "thecha", "tender coconut", "paya", "ellu/sesame", "neer mor", "panta bhat", "kanda/
mixed bhaji", "bhajiya", "parippu vada", "beguni" do not exist as distinct dishes in the catalogue
today, so those zone/weather cells are shorter than the spec's prose list, on purpose. This is a
one-time internal join against data we already control (unlike the Cloudinary image reconciliation,
which bridged two independently-drifting external naming systems) — it only needs redoing if a
dish itself is renamed in the catalogue, and a missing slug would fail loudly at load, not silently.

**Status: loaded and validated at startup, but NOT YET CONSUMED.** `ghar_re/scoring.py` and
`ghar_re/profile.py` don't read `cfg["knowledge_base"]` yet — this step only makes the data
available. `validate.py` stayed 17/17 unchanged, confirming zero behavioural impact so far. Wiring
each consumer (D6 diet-default from `community_diet_default`; BASE region×slot boosts from
`region_slot_prior`; the m_weather comfort-hero target from `comfort_hero`) is separate, later work
— each one changes real scoring/ranking output, so per the RFC-ERR-001 precedent, each should get
its own founder sign-off before landing, not be bundled into this data-loading step.

## D-012 — RFC-DERIV-001 applied: D4's per-slot blend now actually varies by meal slot

**Date:** 2026-07-29 · **Area:** `ghar_re/profile.py` D4, scoring · **Status:** applied

The frozen D4 derivation (`ghar_re_v1_derivation_D1_D7_FROZEN.md:140`) defines a per-slot blend —
`blend_slot[breakfast]=max(blend,0.80)`, `blend_slot[lunch]=blend-0.10`, `blend_slot[dinner]=blend`
— and `config/derivation_params.yaml` already carried the right numbers (`slot_offsets`), but
`derive_theta()` never applied them: `Theta.blend` was one constant value fed into `m_palette()`
regardless of which meal slot was being scored. Founder-approved via `RFC-DERIV-001` (APPLIED).

**Change:** after D3 (which correctly keeps reading the *base* blend, unchanged), compute
`blend_slot` from `ctx["slot"]` and use it as `Theta.blend` — the field `m_palette` actually
consumes. The pre-adjustment base value is preserved in `Theta.meta["blend_base"]` for
explainability/debugging.

**Verified impact (real catalogue, not hypothetical):** for a Punjab→Maharashtra migrant
household, Sarson Ka Saag (Punjab/home) `m_palette` was a flat 0.783 at all three slots before the
fix; after, it's 0.830 (breakfast), 0.698 (lunch), 0.783 (dinner, unchanged) — home food is favored
more at breakfast and less at lunch, matching the spec's intent. Non-migrant households are also
affected at lunch specifically (base blend 1.0 → 0.90), unaffected at breakfast/dinner.

**Verification:** all 17 prior `validate.py` checks stayed green (none depended on the old
constant-blend bug), plus 3 new checks confirming blend varies correctly by slot and the direction
matches spec. Suite is now 20/20.

## D-013 — RFC-CADENCE-001: new BASE module `m_cadence` wires D6's `non_veg_cadence`

**Date:** 2026-07-29 · **Area:** `ghar_re/scoring.py`, `ghar_re/profile.py`, `config/base_weights.yaml`
· **Status:** implemented, PENDING FOUNDER SIGN-OFF before flipping RFC to APPLIED

The 2026-07-29 audit found D6's `non_veg_cadence` (a soft signal named in the frozen D1–D7 spec)
had **no mechanism at all** — no Theta field, no BASE module, no weight. Unlike D4's slot-blend
(item 3), the frozen docs don't specify a formula for this one, so it needed real design, not just
implementation — out of scope for me to invent per CLAUDE.md. The founder supplied the design
directly as `RFC-CADENCE-001` (`Code/RFCs/RFC-CADENCE-001.md`), filed against both the Core Spine's
own register (new entry `SP-F19`) and the D1–D7 register (`D-F8`), per the project's per-file
Future/RFC-register convention — this is the first time this session touched the frozen `Repo/Docs/`
files directly; both edits were append-only additions to the existing register tables, matching the
pattern already used for `SP-F1`–`SP-F18` and `D-F1`–`D-F7` (no change to the frozen mathematical
body of either document).

**What it does:** a new BASE module `m_cadence(dish, th, k_weekend)` — demotion-only, never a
filter, and a no-op for veg/egg dishes. Non-veg dishes get soft-demoted more on weekdays than
weekends, scaled by `Theta.non_veg_cadence` — a home/local-blended scalar (reusing the D4 `blend`
from RFC-DERIV-001) derived from the `community_diet_default` data loaded in item 2 (D-011). New
config: `base_weights.yaml`'s `W_CADENCE=0.30` and `cadence.k_weekend=0.30`, both explicitly tunable
starting points, not spec-derived (a one-line `W_CADENCE=0` fully disables the module — the RFC's
own rollback path).

**Verified impact (real catalogue, not hypothetical):** a Rajasthan household's `Laal Maas` BASE
score drops from 2.885→2.585 on a weekday (`rare_weekend` cadence) but only 3.045→2.955 on a
weekend; a West Bengal household's `Shorshe Ilish` is essentially untouched any day
(`frequent_daily` cadence, ~0 demotion); a WB→Gujarat migrant lands strictly in between (cadence
0.73, demotion −0.081/−0.027). Full table in the RFC §4.

**Verification:** all 20 prior `validate.py` checks stayed green, plus 6 new checks (veg/egg
untouched, demotion direction, blend interpolation, unmapped-state fallback to neutral 0.5,
determinism). Suite is now 26/26. **Founder sign-off given 2026-07-29 — RFC-CADENCE-001 is now
APPLIED** (register updated in `RFCs/REGISTER.md`, Core Spine `SP-F19`, and D1–D7 `D-F8`).

## D-014 — RFC-PAIR-001: `cuisine_dist` corrected to the frozen table; `theta_region` interim at 0.5

**Date:** 2026-07-29 · **Area:** `ghar_re/pairing.py`, `config/pairing_rules.yaml` · **Status:** applied

The audit flagged `distance_weights.yaml` as "loaded but never consumed." Investigation found the
real v1-relevant scope was much narrower than the full 16-block weighted distance function (that
part is genuinely v2/v3 diversity-machinery prerequisite per the Core Spine's own text — building
it now would be over-engineering ahead of need). The actual bug: the pairing hard-gate's
`cuisine_dist` is supposed to be exactly the frozen `cuisine_hierarchy_distance` sub-table, but
`pairing.py` hand-rolled its own version that **conflated `same_broad_region` with `same_group`**
(both scored 0.50 instead of 0.75) and invented an extra "adjacent zone" tier the spec doesn't
define.

**A first draft RFC (`RFC-PAIR-001_cuisine_dist_correction.md`) bundled this fix with silently
keeping `theta_region=0.5`, framing the resulting 5.5% pair tightening as a fixed fact.** A founder
external-review pass (Rev 2, superseding the first draft) correctly separated this into two
questions: (A) the correctness bug — fix unconditionally — and (B) what `theta_region` *should be*
— a product/quality decision needing a human eval, not something that falls out of fixing (A).

**Verified (real catalogue scans + real `recommend()` calls):**
- Fixed code @ θ=0.5: 169/3,074 pairs (5.5%) flip allowed→rejected; 0 flip the other way.
- Fixed code @ θ=0.75: **byte-identical** to today's (buggy) 640-pair allowed set — confirmed as an
  exact set match, not just equal count.
- 30 real household×slot `recommend()` calls: **0/30 changed at θ=0.75**, **3/30 (10%) changed at
  θ=0.5** — concrete examples surfaced (e.g. Galouti Kebab + Kadhi Badi (Bihari) → Galouti Kebab +
  Mirchi Ka Salan) for the founder's natural-vs-odd judgment.
- Founder deferred that judgment call until after using the prototype, rather than deciding from a
  small offline sample now. Per the RFC's own built-in fallback rule ("no live users pre-beta, 0.75
  must be earned"), **shipped with the interim value θ=0.5** (frozen spec default). `theta_region`
  stays a one-line config knob to revisit later — no code change needed to flip it.
- Bundled a zero-behavior-change cleanup: `theta_base` (0.6) moved from a `pairing.py` hardcode into
  `pairing_rules.yaml`, matching every other pairing threshold.

**Process note:** this RFC also touched the Core Spine's own §7 Open Parameters section (an
append-only explanatory note, not a change to the frozen table's values) — see that file for the
matching annotation.

**Verification:** all 26 prior `validate.py` checks stayed green, plus 11 new checks (tier
conformance, config-sourced thresholds, gate behavior, plate-score formula, config-freeze,
determinism). Suite is now 37/37.

## D-015 — GPS location capture wired; `city_tier` derivation deferred (no classification list exists)

**Date:** 2026-07-29 · **Area:** `foofoo/src/app/onboarding/step-2.tsx`, `app.json` · **Status:** applied

Onboarding Screen 2's "Share my location" button was an inert stub (`expo-location` not installed).
Investigation for the real backend `location` payload (`state`/`city`/`city_tier`, read by
`onboarding.py`'s GAP-5 fallback and `ghar_re/profile.py`'s `city_tier_n` derivation) found that
**no city→tier (tier1/tier2/tier3) classification list exists anywhere** — not in the frozen spec,
not in `config/`, not in code. Only the tier *weights* (`{tier1:1.0, tier2:0.6, tier3:0.3}`,
`derivation_params.yaml`) exist. Inventing one would mean picking a real-world standard (RBI/HRA/
Census all differ) — a business rule, not something to assume (CLAUDE.md). Flagged to the founder;
founder chose to ship GPS now and defer tier accuracy rather than block on the missing list.

**Change:** installed `expo-location` (SDK 56-compatible via `npx expo install`); added the
`expo-location` config plugin to `app.json` with a `locationWhenInUsePermission` string (Android
gets `ACCESS_COARSE_LOCATION`/`ACCESS_FINE_LOCATION` automatically). Wired the button:
`requestForegroundPermissionsAsync` → `getCurrentPositionAsync` → `reverseGeocodeAsync` → city/region
fill `OnboardingAnswers.location` (`toProfile.ts` already serialized this shape correctly — no
backend or payload-mapping change needed). `cityTier` is left `undefined`, so the backend's existing
`ans.get("city_tier","tier2")` default (`ghar_re/profile.py`) applies, exactly matching today's
skipped-location behavior. Permission denial, no-result reverse-geocode, and thrown errors all
degrade to an inline message and leave the screen fully usable via the home-state picker — no
blocking, per the Resilience Spec's soft-signal-degrades rule.

**Still open:** a real city→tier classification list (config-driven, e.g. `config/city_tier.yaml`)
is a separate, founder-owned follow-up whenever that data is ready.

**Verification:** `tsc --noEmit` clean; existing 11-test jest suite stayed green (no test coverage
added for the new GPS path — no render-smoke-test harness exists yet for onboarding screens, a known
gap already tracked in the onboarding backlog).

## D-016 — City-tier reference dataset supplied (`config/city_tiers_v1.csv`)

**Date:** 2026-07-29 · **Area:** `config/city_tiers_v1.csv` · **Status:** applied (data only)

D-015 left `city_tier` unset because no city→tier1/tier2/tier3 classification list existed anywhere
(spec, config, or code) — only the tier *weights* did (`derivation_params.yaml`'s `city_tier_n`,
matching the frozen spec's `city_tier_n = {tier1:1.0, tier2:0.6, tier3:0.3}[Q4.city_tier]`,
`ghar_re_v1_0_derivation_D1_D7_FROZEN.md:95`). Founder supplied the missing list directly: 10 tier1
metros + 77 tier2 cities (`city_name,state,tier`). Reference-data population only — no RFC needed,
since the spec's `Q4.city_tier` hook already exists and only its values were missing.

**Note:** the request described this file as following the same pattern as `community_priors.csv`
"backing D6" — checked and that's not quite accurate (that CSV lives under `Repo/Docs`'s seeding-data
folder and seeds a DB table, `kb_community_prior`, not a file under `Code/config/`). The placement
here instead follows D-011's precedent (`config/knowledge_base.yaml` — config-first over empty DB
tables), which is the right match anyway. Also: the request expected 89 lines (1 header + 88 rows);
the actual pasted data is 88 lines (1 header + 87 rows, verified no duplicate cities) — a minor
off-by-one in the request, not something to paper over by inventing an extra row.

**Explicitly NOT done here (separate, deliberately deferred steps):** the Q4→city_tier resolver that
would actually consult this file at onboarding/GPS time; wiring it into `derivation_params.yaml` or
`ghar_re/config.py`'s loaded-file list; city-name alias handling (e.g. spelling variants); the
Delhi-NCR→`local_palette` 8-metro mapping (D4, independent of this file). Until that resolver exists,
GPS-captured `city_tier` still resolves via the D-015 default (`tier2`, unchanged).

## D-017 — RFC-KB-001: `region_slot_prior` (KB §R2) wired into BASE as `PRIOR[zone][slot](x)`

**Date:** 2026-07-30 · **Area:** `ghar_re/scoring.py` (new `m_prior`), `ghar_re/config.py`,
`config/knowledge_base.yaml` · **Status:** applied (`validate.py` 37→49/49)

Audit item 6 (2026-07-29): `config/knowledge_base.yaml`'s `region_slot_prior` (D-011) was loaded and
validated at startup but never read by scoring. This RFC builds that consumer — the first of KB's two
still-unwired sections (the other, `comfort_hero`/`m_weather`, is separate, unstarted).

**Revised once via a claude.ai-side spec review before being marked applied** — going forward the
founder authors/corrects RFCs there (full cross-session context) and hands them to this CLI session
for implementation; see the review's two real catches below.

**Token matching (the real design gap the frozen spec didn't resolve):** checked against the live
810-dish catalogue — about half of `region_slot_prior`'s boost tokens are a single dish name (`poha`,
`idli`), the rest describe a meal eaten together (`roti_sabzi_dal`, `varan_bhaat`, ...) with no
matching single dish — **the catalogue predates this KB structure** (founder-confirmed cause).
Founder ruled out approximating those via `dish_category` (would guess at unstated intent) — resolved
instead with a **whole-word subset match** (`token's words ⊆ dish.slug's words`, split on `-`/`_`):
this makes the combo tokens resolve to 0 **by construction** (no dish's slug contains all of
`roti`+`sabzi`+`dal`) without a hand-maintained skip-list, and self-corrects if the catalogue later
gains a genuinely matching dish. A raw substring check would have been unsafe (`chila` is a substring
of `chicken_enchilada`) — confirmed and avoided. Review catch #1 (§3.1): this makes PRIOR effectively
a per-dish name boost for singleton tokens, which Core Spine §B8 explicitly says PRIOR is **not**
("boosts on attributes... NOT per-dish weights"). Ratified as an accepted v1 data-shape reality (§R2
is authored by name, not attribute) rather than silently violating §B8 — the real fix is re-keying
§R2 to attributes, filed as `KB-F11` in the KB doc's own register (not just this RFC).

**Zone = `th.region_zone`** (pure local zone) — **review catch #2**: the first pass justified this as
"same regional resolution m_weather already uses," which was false — `m_weather` reads no zone at all
today (a generic weather-affinity stub, confirmed by re-reading `scoring.py`). The frozen spec's actual
named field for this class of resolution, D4's `region = zone(Q4) blended with zone(Q3) by blend`
(D1-D7 §4 line 142, feeds "weather comfort-hero resolution" per §3's interface table), has never been
built anywhere — `region_zone` is a different, already-legitimately-used thing (`m_palette`'s local
term, `engine.py`'s S4 carb-attach fallback), not an invented field, but also not spec's blended
`region`. Founder decision: use `region_zone` as a pragmatic v1 choice now rather than invent the
categorical tie-break rule the spec doesn't specify; building the real blended field is deferred to
`KB-F12`, likely paired with the `comfort_hero` work since both would be its first consumers.

**No new weight** — the frozen formula adds `PRIOR[zone][slot](x)` directly (Core Spine line 288, no
`W_PRIOR` in §B9's table); `knowledge_base.yaml`'s existing boost magnitudes are used as-is.

**`usage_tags` gating (second founder decision):** only `Weekend` is gated (via the `is_weekend`
context RFC-CADENCE-001 added) — a `Weekend`-only token applies solely on weekends. Every other tag
(`Festival`/`Comfort`/`Recovery`/`Weather`) stays descriptive-only in v1, deferred to KB-F10 (KB doc
register) — founder: "v2 or v3." Review catch #3 (§4.1): the transcribed config carried one
non-canonical tag, `Weather_summer`, outside KB §R2's own {Daily, Weekend, Festival, Weather, Comfort,
Recovery} set — normalized to `Weather` (config must stay a faithful derivative of the frozen KB, never
a divergent source), and `ghar_re/config.py::_validate()` now asserts every `region_slot_prior`
usage_tag is canonical at startup, so this can't silently re-drift.

**Real, measured impact:** breakfast boosts fire correctly for all 5 zones sampled (Idli/Dosa +0.5,
Upma +0.3, etc.); East-lunch `dal` (+0.3) and South-lunch `poriyal`/`curd_rice` (+0.3) also fire.
**Disclosed limitation:** 5 of 15 zone×slot cells (North/West/Central-lunch, South/East-dinner)
resolve to 0 for every dish today — both their boost tokens are combo-only, a real current KB/catalogue
coverage gap, not a bug (KB-F11 is the real fix). Full `recommend()` check: 12/36 sampled
household×slot×weekend combos changed output; the rest either hit an inert cell or the nudge didn't
cross a rank boundary (same caveat RFC-PAIR-001 noted for its interim tier). Also found (and left
inert, not fabricated): the KB seed's `misal`/`rajma` override entries carry `usage_tags` but no boost
magnitude at all — a content gap in the frozen KB seed table itself.

Filed as Core Spine `SP-F20`; KB doc register gains `KB-F10` (tag gating), `KB-F11` (re-key to
attributes), `KB-F12` (build D4's real blended `region` field) — all OPEN, not "done" entries, per the
KB doc's own convention of only listing OPEN/DEFERRED items.

## D-018 — RFC-CUISINE-002: Plan cuisine filter now served from the live `cuisine_group` master

**Date:** 2026-07-31 · **Area:** `ghar_api/app/main.py` (new `GET /v1/cuisines`), `db.py`,
`foofoo/src/app/plan.tsx` · **Status:** applied

The Plan filter's `CUISINE_GROUPS` array was a hand-maintained mirror of the live 22-row
`cuisine_group` table — could drift. Verified the live schema first (`slug`, `display_name`,
`display_order`, `is_active`; a few extra columns beyond the reference CSV). New read-only
endpoint returns active rows in the table's own order; `plan.tsx` fetches on mount and deletes
the static array. No engine/scoring change. Filed as `RFC-CUISINE-002` in the register.

## D-019 — RFC-CUISINE-001: new BASE module `m_cuisine_pref` + context-aware `conf_k` on `m_palette`

**Date:** 2026-07-31 · **Area:** `ghar_re/scoring.py`, `ghar_re/profile.py`, `config/base_weights.yaml`,
`ghar_api/app/models.py`/`main.py` · **Status:** applied (`validate.py` 49→61/61)

Request-time cuisine selection (`RecommendRequest.cuisine_groups`, session-scoped, never persisted)
now soft-boosts matching dishes (`+W_CUISINE_PREF`) AND dampens `m_palette`'s own authority via the
Core Spine §B9 `conf_k` hook (`PALETTE_DAMP_ON_CUISINE`) — the RFC's reasoning: an explicit "show me
South Indian" doesn't mean the household stopped being North Indian, it means "care less about my
normal regional prior for this request." Both effects are additive/multiplicative on top of the
existing formula — inert (byte-identical) when no selection is present.

**Real-vs-illustrative weight mismatch (flagged, not silently resolved):** the RFC's worked example
for the frozen North→South proof-test assumes the spec's `W_PALETTE=1.00` default; the LIVE config
has been `1.25` since `RFC-TUNE-001` (2026-07-07), predating this RFC. Shipped at the RFC's literal
default (`W_CUISINE_PREF=0.90`) anyway — re-verified the frozen invariant against the REAL 1.25
anchor in `validate.py` (South selection still visibly leans, North still present, margin narrower
than the illustrative example but clearly intact) rather than rescaling unilaterally. Config comment
documents this for whoever tunes it next.

Selections are banked as `signal_event(event_source='adhoc_filter')` (cuisine_groups + selection
count) — reusing the existing generic feedback channel, zero schema change; this is the v2 `S_pref`
cuisine-affinity training signal (`SP-F1`). **Bug found + fixed in the same pass:** `db._theta_to_json`
didn't know about the new `Theta.selected_cuisine_groups` frozenset field, so `/v1/onboarding` crashed
(500, "frozenset is not JSON serializable") — caught by testing the onboarding path after the engine
change, not by `validate.py` (which never exercises the DB-persistence path). Fixed by adding it to
the frozenset→list conversion list alongside `allergens`/`active_modes`/`meat_exclusions`.

Filed as Core Spine `SP-F21`. `plan.tsx`'s selection isn't wired to actually send `cuisine_groups` on
`/v1/recommend` yet — the RFC scoped only the filter's copy/wording there, not the data wiring.

## D-020 — RFC-KB-002: `comfort_hero` (KB §R3) wired into `m_weather` as the regional comfort-set gate

**Date:** 2026-07-31 · **Area:** `ghar_re/scoring.py` (`_comfort_set`, gated `m_weather`),
`ghar_re/reference.py` (`SUBZONE_OF_STATE`), `ghar_re/profile.py` (`Theta.current_state`) ·
**Status:** applied (`validate.py` 61→75/75)

Core Spine §B7 names `m_weather` as resolving to the household's OWN regional comfort hero ("NOT a
generic pan-India pakora") — the pre-RFC code had no regional gate at all. `comfort_set` =
`UNION(home, local)` per weather condition, resolved named-sub-zone → broad-zone → empty
(`SUBZONE_OF_STATE` derived from KB §R3's own split keys, e.g. `West_Maharashtra`) — a boolean set,
deliberately NOT D4's blended scalar `region` field (category-error argument, consistent with
`RFC-KB-001`'s #026 reasoning: a set-membership test needs a different primitive than a scalar
blend). All three positive branches (rain/heat/cold) gate on it; negative/demote branches stay
generic (spec ties no regional set to them).

**Real, measured impact — a large, intentional narrowing:** rain-eligible dishes per household drop
from 193 (any rainy/fried dish, ANY household) to 1–5 (only that household's authored regional
heroes); several (condition, zone) cells have zero authored heroes at all (Karnataka rain;
Central/Northeast summer; West/Central/Northeast cold) → an honest coverage gap, not an error. Full
per-zone×condition table in `RFC-KB-002.md` §5.

Filed as Core Spine `SP-F22`; new `KB-F13` in the KB doc's register (author the missing cells,
rationalize the inconsistent sub-zone splitting across conditions).

## D-021 — RFC-CALIB-001: the cold-start calibration grid + the (previously unbuilt) §1 distance `d(a,b)`

**Date:** 2026-07-31 · **Area:** new `ghar_re/distance.py`, `ghar_re/calibration.py`,
`config/calibration.yaml`; `ghar_re/catalogue.py` (6 new dish fields); `ghar_api/app/main.py`
(`mode: 'calibration'` on `/v1/recommend`), `db.py` (`calibration_completed_at`); `foofoo/.../final-
dish.tsx` · **Status:** applied (`validate.py` 75→87/87)

Applies the frozen `ghar_calibration_matrix_spec_v1`: the Final Dish screen becomes a real 3×5
cold-start calibration grid (3 engine-predicted expected-positives + 2 planted-negatives per slot,
roles engine-assigned and never shown to the user) instead of a plain top-5 visual pass. Built as a
`mode` on the existing `/v1/recommend` surface (not a new endpoint) — normal mode's output is
byte-identical, proven in `validate.py`.

**Scope grew mid-RFC, flagged before proceeding (founder confirmed: build it):** the spec's safety
invariant on planted negatives requires "meal-class distance `d(a,b)` ≥ `theta_calib_sep`" using
"the frozen Core Spine §1 distance" — which turned out to not exist anywhere in the codebase despite
being fully specified (`config/distance_weights.yaml` had every parameter, zero consumers). Built as
new shared infra (`ghar_re/distance.py`, φ-block deltas per §3.1–3.7, reusing `RFC-PAIR-001`'s
`_cuisine_dist` for the Identity block) rather than a scoped-down proxy, since it's frozen-spec
faithful and future consumers (v2 diversity, `S_pref`) need the real thing per spec §7. Required 6
new dish fields (`texture`/`mouthfeel`/`aroma_profile`/`serving_temp`/`fermentation`/`course_all`) —
DB columns already existed, just unloaded by `catalogue.py`.

**Data-completeness finding (affects this AND existing code):** `dish_feature_vector` — the table
backing both `ingredient_idf` (this RFC's `ING` distance block) and `base_ingredients` (the EXISTING
`pairing.py` "not_same_base" hard gate) — is **completely empty** (0 of 810 dishes) in the live DB.
`pairing.py`'s base-cosine gate has silently been a permanent no-op since it was written; the new
`ING` block degrades to a flat maximally-distant delta for every pair (never fabricates similarity
from absent data) — harmless to `theta_calib_sep` comparisons since it's the same constant for every
pair, but real signal is missing until the table is seeded. Not fixed here (catalogue/seeding
data, out of this RFC's scope) — flagged for the founder.

**"Cuisine cluster" interpretation (spec ambiguity, resolved by precedent, not invented):** the
diversity constraint ("≤1 dish per cuisine cluster among the 3 positives... three paneer dishes
forbidden") names no field, and its own illustrative example (paneer) doesn't map cleanly to any
single existing attribute — `dish_category` has no paneer-level granularity, and the natural
ingredient-overlap mechanism is the same defunct `dish_feature_vector` above. Used `cuisine_group`
(the 22-row master already established as "cluster" granularity by `RFC-CUISINE-001`) as the most
defensible available proxy; empirically necessary too — the raw top-3-by-score for a Punjab
household was all `north_indian` before the constraint was enforced.

`theta_calib_sep=0.35`, `sig_floor=0.6`, `negative_palette_ceiling=0.20` are empirically calibrated
against the live catalogue (documented in `config/calibration.yaml`'s comments), not arbitrary.
`calibration_completed_at` is stamped via the existing `/v1/onboarding` submit (a new
`calibration_completed` flag) rather than a new endpoint — Finish/Skip both fire it; the screen is
no longer tap-count-gated (was previously non-skippable, an interim-pass artifact predating this
RFC — the frozen spec requires skippable, so this is the RFC correcting that, not a new regression).

Filed as `RFC-CALIB-001` in the register. Follow-ups (calibration spec's own register, unchanged by
this RFC): `CALIB-F1` (post-tap probe), `CALIB-F2` (preview/debug modes), `CALIB-F3` (v2 `S_pref`
consumer of this banked data).

## D-022 — item 25: Q4/Q3 → `city_tier` resolver built (closes D-016's deferred step)

**Date:** 2026-08-02 · **Area:** new `ghar_re/city_tier.py`; `ghar_re/config.py` (loads
`config/city_tiers_v1.csv`); `ghar_api/app/onboarding.py` (GAP 5), `ghar_api/app/main.py`;
`foofoo/src/onboarding/{OnboardingContext.tsx,toProfile.ts}`, `foofoo/src/app/onboarding/step-2.tsx`
· **Status:** applied (`validate.py` 90→100/100)

D-016 supplied `config/city_tiers_v1.csv` (10 tier1 metros + 77 tier2 cities) but explicitly left
the resolver unbuilt. Until now, every household resolved to the D-015 default (`tier2`) regardless
of GPS-captured city. Built the resolver: `resolve_city_tier(city, state, cfg)` tries an exact
(case/whitespace-normalized) city match first, then falls back to the current/home state's best
tier present in the CSV, then `tier3` if neither city nor state is in the list. `ghar_re/config.py`
loads the CSV alongside the YAMLs (`load->validate->freeze`, same pattern, new `cfg["city_tiers"]`
key with `by_city`/`by_state` maps); `onboarding.py`'s GAP 5 block now calls the resolver instead of
passing through a (never-populated) client-sent `city_tier` — old-shape payloads that already carry
`city_tier` are left untouched, preserving the identity-transform/regression contract.

**Three business rules the frozen spec/CSV didn't specify — founder decisions (2026-08-01), not
invented:**
1. **City matching** — exact match only (case/whitespace-normalized); no alias table (e.g.
   "Delhi-NCR"→"Delhi"). Reusing the existing 8-metro `local_palette` alias list (D4) was considered
   and rejected — D-016 already flagged that mapping as independent of this CSV, and inventing a new
   one here would itself be an unrecorded business rule.
2. **Unmapped city** (not among the 87) → `tier3`, not the old `tier2` default. Treats absence from
   the curated tier1/tier2 list as implicitly smaller-market, and finally gives the `tier3: 0.3`
   weight in `derivation_params.yaml` a live consumer (previously dead code).
3. **State-only fallback** (Q4 skipped → Q3 home-state, RFC-ONBOARD-001 GAP 5) — the CSV has no
   state-level tier column, so the state resolves to the **best tier present among its own cities**
   (any tier1 city in that state ⇒ tier1; else tier2 if any; else tier3). E.g. Maharashtra (has
   Mumbai/Pune) → tier1; Punjab/Uttar Pradesh (tier2 cities only) → tier2.

**Frontend cleanup (same change):** removed the dead `cityTier` field from `OnboardingContext`'s
`location` type and `toProfile.ts`'s payload mapping — it was always `undefined` (D-015: no
classification list existed client-side) and is now resolved server-side from `state`/`city` alone,
so carrying an always-empty field forward would be dead code. Updated the now-stale
step-2.tsx/OnboardingContext.tsx comments that said "no classification list exists yet."

**Explicitly out of scope, tracked separately:** making Q3 (home state) a hard-mandatory field is a
distinct onboarding-flow change (it already gates `Continue` in the UI; the founder wants the
*backend* contract hardened too) — founder chose to track this separately rather than bundle it
here. No RFC filed (matches D-016's reasoning: the spec's `Q4.city_tier` hook already existed; this
only builds the resolution algorithm for values that were already supplied).

---

## D-023 — RFC-DIETFILTER-001: Plan-page "Session Meal-Type Filter" (`session_diet_scope`)

**Date:** 2026-08-04 · **Area:** `ghar_re/filters.py`, `ghar_re/profile.py`, `ghar_re/engine.py`,
`ghar_api/app/models.py`, `ghar_api/app/main.py`, `foofoo/src/lib/gharApi.ts`,
`foofoo/src/app/plan.tsx` · **Status:** applied (`validate.py` 100→112/112)

Item 11 (task list) asked for a Plan-page diet-style filter; the founder's actual requirement was
narrower and more specific than a generic "diet filter": let a user pick "with egg / without egg /
only non-veg" for a single pull, without touching their onboarding diet profile. Filed and applied
as `RFC-DIETFILTER-001` — see `F-010` (PKB feature entry) for the full mechanism. Recorded here
because of the business-rule decisions the RFC settled that a future reader would otherwise have to
reverse-engineer from code:

1. **Product name is "Meal Type", not "Diet Filter"** — avoids implying the user's dietary profile
   changed. `theta.diet` (the onboarding ceiling) is never mutated by this feature; this is a
   session-scoped, tighten-only narrowing, same class as `ctx.weather`/`ctx.active_modes`.
2. **Hard exclude, not soft-prefer** — the opposite mechanism from the sibling Cuisine filter
   (`F-005`/`D-019`). Cuisine never excludes; Meal Type does, because "without egg" only means what
   it says if it actually removes egg dishes rather than just re-ranking them.
3. **No new engine data** — reuses the existing `dish.diet` field (`veg`/`egg`/`non_veg`); the
   founder's own first draft of this RFC had scoped in a new `has_egg`/`meat_types` derivation
   layer, which was explicitly dropped as unnecessary once the existing field was confirmed
   sufficient. `meat_exclusions` (no-beef/no-mutton within non_veg) was split into a separate future
   RFC (Core Spine SP-F25) rather than block this one — it needs real ingredient-level meat-ontology
   work `dish.diet` can't provide.
4. **Founder-confirmed open items:** an out-of-range request (outside the caller's diet ceiling)
   silently defaults to `ALL` for that pull and logs the anomaly — never a 400 — since the backend
   controls the client's entire option set, so an out-of-range value is a client bug, not hostile
   input. A scope that narrows a slot to zero eligible dishes follows the existing honest under-fill
   behavior (Error Handling Spec §13), never a silent fallback to `ALL`.
