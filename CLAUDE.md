# CLAUDE.md — Ghar (Foo'Foo')

Operating instructions for Claude Code on this project. Keep this file lean
(< 200 lines). It points to the authoritative specs; it never restates them.

## What this project is
Ghar is a taste-and-indulgence-first Indian meal recommendation app (iOS +
Android). The engine recommends a *decision dish* (the variable hero); staples
(roti/rice) are editable defaults, never recommended. Built part-time by a
non-technical solo founder — optimize for clarity and maintainability over
cleverness. Another engineer, or another LLM, should understand the code fast.

## Repos & stack
- `Ghar/Code/` = all running code: FastAPI (`ghar_api/`), frozen engine
  (`ghar_re/`), config (`config/`), RFCs (`RFCs/`), migrations, and the Expo +
  React Native + TypeScript frontend (`foofoo/`). This file lives at `Code/`.
- `Ghar/Repo/` = Docs: frozen specs, Knowledge Base, research, roadmap.
- Backend: Supabase / Postgres · Images: Cloudinary · Builds: EAS.

## Environment constraints (important)
- Runs under a **non-admin macOS account ("projects")**. Never use Homebrew or
  admin/global installs. Use project-local npm deps and a Python venv only.
- The founder **cannot locate hidden dotfiles**. Use visible filenames
  (e.g. `ghar_settings.txt`, not `.env`). Never ask the founder to hand-edit
  files inside hidden folders — you edit them.
- Runtime settings come from environment variables, never hidden dotfiles:
  `SUPABASE_DB_URL`, `GHAR_ENV` (local|prod), `GHAR_LOG_LEVEL`, `GHAR_LOG_DIR`,
  `GHAR_LOG_RETENTION_DAYS`, `GHAR_LOG_CONSOLE`. Sensible defaults so the app runs
  with none set. `GHAR_ENV` is the single dev-vs-prod switch (verbose error detail
  locally; safe generic messages in prod).
- Prefer terminal commands over VS Code GUI steps. When creating a file, give a
  `cat > path << 'EOF'` block, not click-through instructions.
- Start the API only with `./start.sh` (run from `Code/`). Never give or run a
  raw `uvicorn` command.
- Give exact commands, one step at a time, and pause for confirmation before the
  next step.

## Think in features, then files
Reason about the affected *feature* before the files:
feature → modules → files → functions. Never start from an individual file
without understanding the feature it implements.

## Before implementing any change
1. Identify the affected feature(s).
2. Read the relevant frozen specification(s) (see Source of truth).
3. Read the existing implementation.
4. If implementation and spec disagree, **stop and report it** — the spec is
   authoritative. Do not resolve the conflict by matching the code.
5. If there's no conflict, explain your approach before writing code.
6. After implementing, update any implementation/operational docs and the
   relevant wiki page the change affects — in the same change, not later.

## Never invent requirements
If information needed to implement something is missing: **ask.** Do not assume,
do not invent business rules, do not infer behavior beyond what the specs define.

## Source of truth — the frozen specs are authoritative
Result of months of work; **frozen**. Reference them; never regenerate,
paraphrase, or duplicate them. They live under `Ghar/Repo/Docs/` (folder-based;
paths verified 2026-07-23):
- RE Core Spine — `01 Recommendation Engine/ghar_re_v1_0_core_spine_FROZEN.md`
- Derivation layer D1–D7 — `01 Recommendation Engine/ghar_re_v1_0_derivation_D1_D7_FROZEN.md`
- Knowledge Base — `02 Knwledge Base/ghar_knowledge_base_v0_2.md` (folder name is
  misspelled "Knwledge" on disk — that is the real path)
- Locked catalogue — `05-2 Seeding Data/Data/ghar_dishes_catalogue_v1_LOCKED.csv`
- Execution plan — `ghar_execution_roadmap_v1.md` (directly in `Docs/`)
- Config source-of-truth — the YAMLs in `Code/config/` (`base_weights`,
  `filters`, `pairing_rules`, `q15_weights`, `distance_weights`,
  `derivation_params`, `weather_rules`). No `config/README.md` exists.
- Logging & Observability Spec — `Code/docs/Code - Assisstance/ghar_logging_observability_spec_v1.md`
- Error Handling & Resilience Spec — `Code/docs/Code - Assisstance/ghar_error_handling_resilience_spec_v1.md`
  (these two currently sit under `Code/docs/`, not `Repo/Docs/`; move them to
  `Repo/Docs/` for consistency if you prefer, and update these paths.)

Because these live in the Docs repo, a Claude Code session launched from `Code/`
must be given read access to `Ghar/Repo/` (e.g. `--add-dir`) — otherwise the
"read the spec first" rule above cannot run. Verify/fix these paths on first use.

## Documentation has three roles (never create a second source of truth)
1. **Specification** (the frozen docs above) — defines the system. Never
   rewritten. Authoritative.
2. **Implementation docs** — how the code implements the spec: coding
   conventions, API design, folder structure, testing, deployment. Evolve with
   the code.
3. **Operational docs** — setup, build, local dev, troubleshooting. Evolve.

Implementation/operational docs may *link to* a spec; never restate its content.

## Project Knowledge Base (feature wiki)
A living, non-coder-friendly knowledge base at `Code/docs/knowledge_base/` (see
its `00_PKB_GUIDE.md`) — one page per
feature, each covering: feature name, description, reason/algorithm used, UI/UX
note, files impacted, DB tables impacted, classes/functions, and anything a new
joiner needs. It documents how the code implements features and their impact /
dependencies; it must **never** duplicate the frozen specs. It lives in the code
repo so it updates in the same change as the code it describes. Update it
whenever an implementation change affects its content — never as placeholders.

## When to create docs
Create a document only when it becomes relevant. **No placeholder or empty
documents.** Keep each concise and useful; update it in the same change that
would otherwise make it stale. Documentation must not go stale.

Planned implementation docs (create when earned, not upfront):
`08_CODING_STANDARDS.md` · `06_API_STANDARDS.md` · `09_TESTING_STANDARDS.md`.

## Engineering principles
- Readability over clever implementations; explicit over implicit behavior.
- One responsibility per module; small, focused functions; no deep nesting;
  no large files or classes; avoid duplication.
- Separate presentation, business logic, recommendation logic, and data access.
- Descriptive names; avoid non-standard abbreviations.
- Comment the *business reasoning*, not the obvious mechanics.
- **Never hardcode recommendation weights, thresholds, penalties, or business
  rules** — they live in `config/`, loaded → validated → frozen in memory → run.
- Every recommendation must be **explainable** (traceable to weights + matches).
- Performance: correctness first, then maintainability, then performance. Add
  complexity only for *measured* performance problems, never anticipated ones.
- Design for future scale without over-engineering the MVP.
- Version scheme is **v1 / v2 / v3** — never "v1.5".

## Recommendation engine
The v1 engine is **deterministic**: identical inputs (profile + context) produce
identical output. Any refactor or optimization must preserve output exactly —
verify with a fixed-input regression test. The engine's behavioral contract
lives in the frozen spine; never add or change behavioral rules in code.

## Logging
Per the Logging & Observability Spec; never restate it in code.
- Every module: `logger = get_logger(__name__)` from the `ghar_logging` package
  (named `ghar_logging`, NOT `logging` — that shadows the stdlib). Never `print()`;
  never `logging.basicConfig()` or handler setup inside a module.
- `logger.exception(...)` inside `except`, never `logger.error("failed")`.
- Log successes and failures (START → SUCCESS/ERROR); aggregate batch work into one
  summary line, never one line per row.
- Never log secrets or PII — no `SUPABASE_DB_URL`, passwords, tokens, names, emails.
  IDs and host names only.
- Timestamps are IST; format, levels, categories, request-id, and retention are fixed
  by the spec. Logs are ephemeral diagnostics — explainability and behavioural data
  belong in the event tables, never in logs.

## Error handling & resilience
Per the Error Handling & Resilience Spec. Two principles govern everything:
1. Safety fails CLOSED — any error evaluating a hard/safety filter EXCLUDES the dish,
   never includes it. A per-dish safety failure drops that dish and continues; a
   safety-subsystem failure (e.g. missing allergen cache) REFUSES the request.
2. Never sacrifice correctness for completeness — return fewer than 7 (or 0) plates
   rather than relax a safety filter, fabricate a default, or guess missing data.
- Soft signals (weather, signature, KB priors) DEGRADE on failure — skip the signal,
  still return a recommendation. They never fail the request.
- Validate input at the boundary (Pydantic) → 4xx; unexpected internal state → 5xx.
  Config, DB, and safety-cache presence are verified at startup; the app refuses to
  boot on failure. Startup fails hard; runtime contains.
- Use the `GharError` hierarchy; central FastAPI handlers map type → response and log
  once with `logger.exception` + the `request_id`. Never leak tracebacks or SQL to
  clients. Never `except: pass`; catch only where recovery is possible, else bubble.
- Every error carries a registered code (governed register — don't invent codes ad
  hoc) and the `request_id`. No partial recommendations; wrap multi-step writes in a
  transaction (no half-committed state). Retry transient errors only, bounded backoff,
  never infinitely. An empty/thin candidate pool is a handled 200 outcome, not an error.
- Error paths must preserve the engine's deterministic contract.

## Database rules
Every object needs a clear purpose, appropriate primary/foreign keys, indexes
based on real query patterns, constraints where applicable, and audit fields
where appropriate. Design for efficient filtering, ranking, and retrieval.
Migrations are **immutable**: never edit an existing migration; create a new one
for every schema change (001–031 frozen; new features start at 100+).

## Testing
Two levels: **unit tests** for individual functions/modules (each D1–D7 derivation, each
BASE scoring module, filters, config load/validate/freeze) and **integration tests** for
cross-layer behaviour (onboarding → θ → filter → score → pair → assemble-7, API endpoints,
the seed loader). Add fixed-input **regression tests** for the engine — deterministic
output must not change on a refactor (see Recommendation engine).
- **Safety rules** (allergen / Jain / veg-day / fasting / child / elder floors) are enforced
  in code and covered by tests — never left to guidance alone, never weakened or skipped to
  make a change pass.
- **Cadence (founder-set):** run the relevant **unit** tests after each step — fast, and a
  task isn't done until they pass with nothing previously green regressed. The heavier
  **integration / regression / safety** suite runs before a commit that touches the engine
  or shared logic (say it's running first); pure-UI commits skip it. **E2E / visual** runs
  only on request. Never spin up the heavy suites on every small change.
- If a change legitimately alters expected output, update the affected snapshot in the same
  change and flag it for review; never edit a test only to silence a failure.
- The authoritative required-test lists live in the specs (Error-Handling Spec §20, Logging
  Spec §14, execution-roadmap Phase 4) and in `09_TESTING_STANDARDS.md` when earned — do not
  restate them here.

## Git
You prepare and create commits on the founder's behalf. Before committing: verify the
code runs; run the tests appropriate to the change (the engine regression/integration
suite for anything touching the engine or shared logic); update affected docs; and
review the diff for unintended changes. Summarize the diff before committing.
Commit messages explain the business purpose, not just the technical change.
Never mix unrelated changes in one commit.

## Definition of Done
A task is done only when: implementation is complete; tests are updated where
appropriate; affected docs and the relevant PKB documents are updated; the code
follows these standards; and no conflict with a frozen spec remains.

## Keep the Project knowledge base in sync
The Claude.ai Project holds copies of this file and
`docs/knowledge_base/00_PKB_GUIDE.md` in its knowledge base — the chat side reads
those copies, not the repo. The repo is authoritative. **Whenever you modify
either file, end your response with a clear, explicit reminder that the founder
must re-upload the changed file to the Project's knowledge base**, or the
chat-side copy will silently drift out of date.

## Change discipline
- No engine or spec change without an RFC recorded in the relevant file's
  Future/RFC register (per-file registers — no central ADR in v1).
- If a request conflicts with these standards, **explain the trade-off before
  proceeding** — never silently violate them.
- The Logging and Resilience specs carry frozen contracts (format, levels, taxonomy,
  error codes, recovery rules). Changing a contract element goes through that spec's
  Future/RFC register — same discipline as the engine specs.
- These standards hold for the whole project unless the founder says otherwise.