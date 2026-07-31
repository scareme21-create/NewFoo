# Ghar DB — Phase 3 Architecture · Section 3 of 4: The Event Stream

*Section 3 of 4: (1) Global/reference core -> (2) Tenant + theta -> **(3) Event stream** -> (4) Dormant hooks. This is the part engineered for 1M+ users - append-only, time-partitioned, UUIDv7-keyed. It captures what the engine showed, why, and what the user did, at the grain that lets v2/v3 learn without a re-migration. Two separate families on purpose: the TRUSTWORTHY signal (recommendation + selection/cooked/calibration) that the engine may consume, and the RAW analytics telemetry (swipe/dwell/search) that must be validated before it is trusted.*

*Status: DRAFT for review. Builds on Sections 1-2 (references dish, meal_slot, app_user, meal_plan_entry, config_snapshot).*

---

## 3.0 Principles for this section (from Phase 2)

- **Append-only.** Events are never updated or row-deleted; they age out by retention (B3) via partition drop.
- **Time-partitioned from migration 001** (Round 1 scale consequence). Monthly partitions on `created_at`. This is the one structure that would be agony to retrofit at 1M users, so it is built partitioned while empty.
- **UUIDv7 primary keys** (Round 1 4b) - time-ordered, so inserts stay local to the newest partition and indexes stay tight.
- **Two families, separate tables** (Round 2 / analytics best-practice): trustworthy `recommendation_event` + `signal_event` (engine may consume) vs high-volume `analytics_event` (validate before trust). Different volume, different consumer, different retention - never co-mingled.
- **Every recommendation stamps `config_version / spine_version / kb_version`** (Round 2.2b) for full reconstructability.
- **DYNAMIC theta context lives ONLY here** (Round 2.6), in the recommendation's context snapshot.

> **UUIDv7 note:** Postgres 18 has native `uuidv7()`. On earlier/current Supabase, generate UUIDv7 in the app layer (or a small SQL function) - do NOT fall back to random `gen_random_uuid()` on these tables, as that loses the insert-locality benefit that matters at scale.

---

## 3.1 The recommendation pull + its plates

A single "pull" = one generation of the 7 plates for a (user, slot, context). It has a header (the pull + its context snapshot) and 7 detail rows (one per plate, with the component breakdown + why-payload). This is the per-plate grain locked in Round 2.3 with the Option-2 component breakdown locked in Round 2.3b.

### recommendation_pull  *(Event - header)*
```sql
create table recommendation_pull (
  id             uuid primary key,            -- UUIDv7 (app-generated)
  app_user_id    uuid not null,               -- soft ref (no FK: append-only, survives user anonymization)
  meal_slot_id   uuid not null,
  plan_date      date,

  -- version stamps (audit / reconstructability)
  spine_version  text not null,
  kb_version     text not null,
  config_version text not null,

  -- DYNAMIC context snapshot (the ONLY home for transient theta): weather, active modes, slot,
  -- effective Q15 gain, rho_disc, weekday, season, ad-hoc filters applied this pull, candidate-set size
  context        jsonb not null,

  gen_ms         int,                          -- operational telemetry: generation time
  candidate_count int,                         -- #dishes eligible after filters
  created_at     timestamptz not null default now()
) partition by range (created_at);
create index idx_recpull_user_time on recommendation_pull(app_user_id, created_at desc);
```

### recommendation_plate  *(Event - detail, per-plate)*
```sql
create table recommendation_plate (
  id             uuid primary key,            -- UUIDv7
  pull_id        uuid not null,               -- -> recommendation_pull.id (soft ref; same partition window)
  app_user_id    uuid not null,               -- denormalized for retention/anonymization + query
  rank           int not null,                -- 1..7 position shown

  -- the plate
  plate_type     text not null,               -- pair | single | standalone
  hero_dish_id   uuid not null,
  pair_dish_id   uuid,
  support_carb_dish_id uuid,

  -- scores
  plate_score    numeric not null,
  -- Option-2 component breakdown (Round 2.3b): BASE + each module + GAIN + pairing, per plate
  score_breakdown jsonb not null,             -- {base:{palette:..,slot:..,weather:..,sig:..,age:..,house:..,season:..,effort:..}, gain_q15:.., pairing_compat:.., s_pref:0, s_cohort:0, penalty:..}
  -- structured explainability payload (Round 2.4): top drivers + matched attributes + theta fields used
  why_payload    jsonb not null,

  -- outcome (set by a later signal_event; denormalized here for fast training reads)
  was_picked     boolean not null default false,
  picked_at      timestamptz,

  created_at     timestamptz not null default now()
) partition by range (created_at);
create index idx_recplate_pull on recommendation_plate(pull_id);
create index idx_recplate_user_time on recommendation_plate(app_user_id, created_at desc);
create index idx_recplate_hero on recommendation_plate(hero_dish_id);
```
*This is the training-grade record. `score_breakdown` is what lets v2 generalize over tag/component dimensions (reject a plate high on "fried-comfort" -> down-weight that dimension, not just the dish). `why_payload` is the stored explanation (built at rec time when all intermediates exist in memory). `was_picked` is a denormalized convenience updated when the corresponding `selection` signal_event arrives (the signal_event is the source of truth; this flag is a fast-read mirror).*

*Retention (B3): full `score_breakdown` + `why_payload` kept **6 months**, then a compaction job nulls those two jsonb columns and keeps the row (score, dishes, was_picked, version stamps) ~5 years.*

---

## 3.2 The trustworthy behavioural signal

One table for the signals the engine is allowed to learn from: calibration (v1), selection (v1, primary soft signal), adhoc_filter (v1), cooked (v3 hard signal). Kept apart from raw analytics so the engine never accidentally consumes un-validated telemetry.

### signal_event  *(Event)*
```sql
create table signal_event (
  id             uuid primary key,            -- UUIDv7
  app_user_id    uuid not null,               -- soft ref (anonymizable)
  event_source   text not null,               -- calibration | selection | adhoc_filter | cooked  (taxonomy)
  occurred_at    timestamptz not null,

  -- what the signal is about (nullable by source)
  dish_id        uuid,                        -- dish the signal concerns (calibration cell, cooked dish)
  meal_plan_entry_id uuid,                     -- selection/cooked -> the plan row it acts on
  source_plate_id uuid,                        -- selection -> the recommendation_plate it came from (null if search/browse)
  meal_slot_id   uuid,
  plan_date      date,

  -- signal detail (source-specific, structured)
  payload        jsonb not null default '{}'::jsonb,
  --   calibration: {slot, cell_role: expected_positive|planted_negative, tapped: bool, followup: {...}}
  --   selection:   {is_supersede: bool, superseded_plate_id, plate snapshot}
  --   adhoc_filter:{filter_changed, from, to, session_id}
  --   cooked:      {confirmed: true, has_photo: bool}

  strength       text,                         -- soft | hard | seed | contextual  (denormalized from source)
  created_at     timestamptz not null default now()
) partition by range (created_at);
create index idx_signal_user_time   on signal_event(app_user_id, occurred_at desc);
create index idx_signal_source      on signal_event(event_source);
create index idx_signal_dish        on signal_event(dish_id);
```
*The `selection` trail lives here (each re-selection is a row; `is_supersede` marks a changed-mind pick; superseded picks are retained as partial-affirmative signal - Round 3 2c). `calibration` rows carry `cell_role` + `tapped` so a "planted-negative that was actually tapped/liked" is distinguishable from a normal like (Round 4.1). `cooked` (v3) is the hard signal; until then `selection` (assumed-cooked) is primary. Retention (B3): **indefinite** - this is the gold, and it is low-volume.*

---

## 3.3 Raw analytics telemetry (validate before trust)

High-volume passive UX signal (F21) + search (F20). Deliberately a separate family: the engine does NOT consume this in v1; it is collected from the day the UI ships, validated over time, and only fed into learning (v2) once each signal's meaning is confirmed. Shortest retention.

### analytics_event  *(Analytics)*
```sql
create table analytics_event (
  id           uuid primary key,              -- UUIDv7
  app_user_id  uuid not null,                 -- soft ref (anonymizable)
  event_type   text not null,                 -- swipe | dwell | like | dislike | share | pageview | tap | ...
  occurred_at  timestamptz not null,
  screen       text,                          -- where it happened
  dish_id      uuid,                          -- if the event concerns a dish
  properties   jsonb not null default '{}'::jsonb,   -- {dwell_ms, direction, position, ...}
  session_id   uuid,
  created_at   timestamptz not null default now()
) partition by range (created_at);
create index idx_analytics_user_time on analytics_event(app_user_id, occurred_at desc);
create index idx_analytics_type on analytics_event(event_type);
```
*Retention (B3): raw kept **3 months**, then rolled up into `analytics_daily_agg` and raw dropped.*

### search_event  *(Analytics)*  [F20]
```sql
create table search_event (
  id            uuid primary key,             -- UUIDv7
  app_user_id   uuid not null,                -- soft ref
  query_text    text,
  filters       jsonb not null default '{}'::jsonb,   -- filter set applied (snapshot)
  result_count  int not null,                 -- 0 => zero-result (catalogue-gap signal)
  clicked_dish_id uuid,                        -- if a result was acted on
  occurred_at   timestamptz not null,
  created_at    timestamptz not null default now()
) partition by range (created_at);
create index idx_search_user_time on search_event(app_user_id, occurred_at desc);
create index idx_search_zero on search_event(result_count) where result_count = 0;  -- catalogue-gap report
```
*Zero-result searches are explicitly captured (Round 4.4) - "what users look for and don't find" tells you which dishes to add. Retention: raw **3 months**; zero-result queries kept aggregated longer for the catalogue-gap report.*

### analytics_daily_agg  *(Analytics - rollup, survives raw purge)*
```sql
create table analytics_daily_agg (
  day          date not null,
  app_user_id  uuid,                          -- null row = global aggregate
  metric       text not null,                 -- e.g. dwell_ms_avg, swipes, searches, zero_result_searches
  dish_id      uuid,
  value        numeric not null,
  primary key (day, app_user_id, metric, dish_id)
);
```

---

## 3.4 Partitioning & retention mechanics

- **Partition key:** `created_at`, **monthly** range partitions on `recommendation_pull`, `recommendation_plate`, `signal_event`, `analytics_event`, `search_event`.
- **Automation:** a scheduled job (pg_partman or a cron function) pre-creates next month's partitions and drops/【archives expired ones per B3.
- **Retention actions:**
  - `recommendation_plate`: at 6 months, compaction nulls `score_breakdown` + `why_payload` (keep the row); drop compressed partitions ~5y.
  - `analytics_event` / `search_event`: at 3 months, roll up to `analytics_daily_agg`, then drop the raw partition.
  - `signal_event`: **never dropped** (gold, low-volume) - stays partitioned for query locality, not for expiry.
- **Why no FKs on event tables:** append-only + anonymization + partition-drop make hard FKs a liability (they block drops and break on user anonymization). Referential correctness is guaranteed by write-time validation, not DB FKs. Dishes are never hard-deleted (Section 1), so dish refs never dangle.

---

## 3.5 How the outcome loop closes (write path)

1. Engine generates 7 plates -> one `recommendation_pull` (context snapshot + version stamps) + 7 `recommendation_plate` rows (breakdown + why).
2. User finalizes a plate -> a `signal_event` (`event_source=selection`, `source_plate_id` set) + upsert `meal_plan_entry` (state=selected) + set `recommendation_plate.was_picked=true` on that plate.
3. User changes mind -> another `selection` signal_event (`is_supersede=true`, points at prior plate) + meal_plan_entry upserted; prior pick retained in the event trail as partial-affirmative.
4. (v3) User confirms cooking in the diary -> `signal_event` (`event_source=cooked`) + meal_plan_entry state=cooked. Until v3, latest `selection` = assumed-cooked.
5. Passive UX -> `analytics_event` / `search_event`, collected but not consumed by the engine until v2 validation.

---

## 3.6 Section-3 governance annotations

| Table | Class | Retention | Keys | Consumed by engine? | Failure |
|---|---|---|---|---|---|
| recommendation_pull | Event | 6mo full -> compact | UUIDv7, monthly partition | write-side (produces) | rec timeout -> serve best-available, still log what shipped |
| recommendation_plate | Event | 6mo breakdown/why -> null, ~5y row | UUIDv7, partition | v2 training (breakdown) | phi-missing dish never enters a plate (Section 1) |
| signal_event | Event | **indefinite** (gold) | UUIDv7, partition | v1 selection/calibration; v3 cooked | illegal transition rejected upstream |
| analytics_event | Analytics | 3mo raw -> agg | UUIDv7, partition | **v2 only, post-validation** | best-effort; loss is non-critical |
| search_event | Analytics | 3mo raw (zero-result agg longer) | UUIDv7, partition | v2 only | best-effort |
| analytics_daily_agg | Analytics | long | composite | reporting | - |

---

## 3.7 Migration order (continues 001-013)
```
014_partition_helpers      (pg_partman or cron fn; UUIDv7 fn if pre-PG18)
015_recommendation_pull    (partitioned)
016_recommendation_plate   (partitioned)
017_signal_event           (partitioned)
018_analytics_event        (partitioned)
019_search_event           (partitioned)
020_analytics_daily_agg
```

---

## 3.8 Decisions locked in this section (rationale record)

1. **Two families, separate tables.** Trustworthy `recommendation_*` + `signal_event` (engine may consume) vs raw `analytics_event`/`search_event` (validate first). Prevents un-validated telemetry from ever contaminating recommendations, and matches the log-then-act sequencing (UI ships -> collect -> validate -> act in v2).
2. **Pull header + per-plate detail** (not one fat row). Per-plate grain with Option-2 `score_breakdown` + `why_payload` = explainability + generalizable v2 learning.
3. **UUIDv7 + monthly range partitioning from day one** on all event tables. The one thing too painful to retrofit at 1M users; built empty now.
4. **No FKs on event tables.** Append-only + anonymization + partition-drop make FKs a liability; integrity is write-time-validated; dishes never hard-delete so refs never dangle.
5. **Retention asymmetry enforced structurally.** Gold (`signal_event`) never dropped; fat (`recommendation_plate` breakdown, raw analytics) compacted/rolled-up early - the lean-now policy is implemented as partition lifecycle, raised later via config.

*Next: Section 4 - Dormant hooks (ingredient-substitution, dish_macro, recipe canonical+private, pantry, grocery, family voting, cooking diary, festive collection, device/notification) - built empty/lightly-used so their features drop in without a restructure.*
