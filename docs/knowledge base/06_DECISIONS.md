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
alias map for spelling/punctuation variants; `Hyderabadi Biryani (Veg) → veg_biryani` is a
best-guess — override in the script + re-run if wrong). `CLOUDINARY_CLOUD_NAME` is set to
`dylo8xspn`; a sample delivery URL with the app's transforms returns HTTP 200. Images are live on
the Plan page.

**Final Dish (onboarding) — interim visual pass:** the grid now loads real, profile-fit dishes +
Cloudinary images from `/v1/recommend` (one call per slot, inline profile since onboarding isn't
persisted until Finish; falls back to a placeholder grid if the API is unreachable). This is
**visual only** — likes are NOT posted. The frozen cold-start *calibration* design (per slot: 3
expected-positives + 2 planted-negatives with `cell_role`; `ghar_db_phase2_FINAL_v1.md:54`) is a
separate RFC: its selection algorithm is unspecified ("engine design, invisible") and unbuilt, and
calibration is deliberately **v1-inert** (spine `S_pref=0`; it seeds v2). So we do not fake
calibration events from this screen. `getRecommendation` gained an optional inline-`profile` arg
for this pre-persistence call.
