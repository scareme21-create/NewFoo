# CLAUDE.md — Ghar (Foo'Foo')

Operating instructions for Claude Code on this project. Keep this file lean (< 200 lines).
It points to the authoritative specs; it never restates them.

## What this project is
Ghar is a taste-and-indulgence-first Indian meal recommendation app (iOS +
Android). The engine recommends a *decision dish* (the variable hero); staples
(roti/rice) are editable defaults, never recommended. Built part-time by a
non-technical solo founder — optimize for clarity and maintainability over
cleverness. Another engineer, or another LLM, should understand the code fast.

## Repos & stack
- Single repo `Ghar/Code/`: FastAPI (`ghar_api/`), frozen engine (`ghar_re/`),
  config (`config/`), RFCs (`RFCs/`), migrations, the Expo + React Native +
  TypeScript frontend (`foofoo/`), and docs incl. frozen specs (`docs/Repo
  Docs/`, consolidated here 2026-07-31 — no separate repo, no `--add-dir`).
- Backend: Supabase / Postgres · Images: Cloudinary · Builds: EAS.

## Environment constraints (important)
- Runs under a **non-admin macOS account ("projects")** — never Homebrew or
  admin/global installs; project-local npm deps and a Python venv only.
- The founder **cannot locate hidden dotfiles**. Use visible filenames (e.g.
  `ghar_settings.txt`, not `.env`); never ask them to hand-edit hidden folders.
- Runtime settings are env vars, never hidden dotfiles: `SUPABASE_DB_URL`,
  `GHAR_ENV` (local|prod — the dev-vs-prod switch: verbose errors locally, safe
  generic ones in prod), `GHAR_LOG_LEVEL/DIR/RETENTION_DAYS/CONSOLE`. Sensible
  defaults so the app runs with none set.
- Prefer terminal commands over VS Code GUI steps (`cat > path << 'EOF'`, not
  click-through instructions). Start the API only with `./start.sh` (from
  `Code/`) — never a raw `uvicorn` command.
- Give exact commands, one step at a time, and pause for confirmation before
  the next step.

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
paraphrase, or duplicate them. They live under `Code/docs/Repo Docs/`
(folder-based; consolidated from the old `Ghar/Repo/Docs/` sibling repo
2026-07-31 — paths verified same day):
- RE Core Spine — `01 Recommendation Engine/ghar_re_v1_0_core_spine_FROZEN -- todo.md`
  (the `-- todo` suffix is the founder's own file-tracking convention for
  "carries pending register entries," not a sign the content is unfinished)
- Derivation layer D1–D7 — `01 Recommendation Engine/ghar_re_v1_0_derivation_D1_D7_FROZEN.md`
- Calibration matrix spec — `01 Recommendation Engine/ghar_calibration_matrix_spec_v1_FROZEN -- todo.md`
- Knowledge Base — `02 Knwledge Base/ghar_knowledge_base_v0_2.md` (folder name is
  misspelled "Knwledge" on disk — that is the real path)
- Locked catalogue — `05-2 Seeding Data/Data/ghar_dishes_catalogue_v1_LOCKED.csv`
- Execution plan — `ghar_execution_roadmap_v1.md` (directly in `Repo Docs/`)
- Config source-of-truth — the YAMLs in `Code/config/` (`base_weights`,
  `filters`, `pairing_rules`, `q15_weights`, `distance_weights`,
  `derivation_params`, `weather_rules`, `knowledge_base`, `calibration`). No
  `config/README.md` exists.
- Logging & Observability Spec — `Code/docs/Code - Assisstance/ghar_logging_observability_spec_v1.md`
- Error Handling & Resilience Spec — `Code/docs/Code - Assisstance/ghar_error_handling_resilience_spec_v1.md`

Everything above now lives inside `Code/` — no second repo, no `--add-dir`
needed. Verify/fix these paths on first use anyway (folders can still get
reorganized by hand).

## Documentation has three roles (never create a second source of truth)
1. **Specification** (the frozen docs above) — defines the system. Never
   rewritten. Authoritative.
2. **Implementation docs** — how the code implements the spec: coding
   conventions, API design, folder structure, testing, deployment. Evolve with
   the code.
3. **Operational docs** — setup, build, local dev, troubleshooting. Evolve.

Implementation/operational docs may *link to* a spec; never restate its content.

## Project Knowledge Base (feature wiki)
A living, non-coder-friendly knowledge base at `Code/docs/knowledge base/` (see
its `00_PKB_GUIDE.md`) — one page per feature: name, description, reason/algorithm
used, UI/UX note, files/DB tables impacted, classes/functions, anything a new
joiner needs. Documents how the code implements features and their impact/
dependencies; **never** duplicates the frozen specs. Lives in the code repo so it
updates in the same change as the code it describes — never as placeholders.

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
- Every module: `logger = get_logger(__name__)` from `ghar_logging` (NOT stdlib
  `logging`). Never `print()`, `logging.basicConfig()`, or per-module handler setup.
- `logger.exception(...)` inside `except`, never `logger.error("failed")`. Log
  START → SUCCESS/ERROR; aggregate batch work into one summary line, not per-row.
- Never log secrets or PII (no DSN, passwords, tokens, names, emails) — IDs/hosts only.
- Timestamps/format/levels/categories/request-id/retention are spec-fixed. Logs are
  ephemeral diagnostics — explainability/behavioural data belongs in event tables.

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
- Use the `GharError` hierarchy; central FastAPI handlers map type → response, logging
  once with `logger.exception` + `request_id`. Never leak tracebacks/SQL to clients;
  never `except: pass` — catch only where recovery is possible, else bubble.
- Every error carries a registered code (don't invent ad hoc) + `request_id`. No
  partial recommendations; multi-step writes are one transaction. Retry transient
  errors only, bounded backoff. An empty/thin pool is a handled 200, not an error.
- Error paths must preserve the engine's deterministic contract.

## Database rules
Every object needs a clear purpose, appropriate primary/foreign keys, indexes
based on real query patterns, constraints where applicable, and audit fields
where appropriate. Design for efficient filtering, ranking, and retrieval.
Migrations are **immutable**: never edit an existing migration; create a new one
for every schema change (001–031 frozen; new features start at 100+).

## Testing
Unit + integration + fixed-input regression (the engine is deterministic — a refactor must
prove byte-identical output, never assume it). Safety rules are enforced in code AND always
tested, never left to guidance alone. Founder-set cadence: unit tests after each step;
the full `validate.py` suite before a commit touching the engine/shared logic; E2E only on
request. Full detail (where tests live, how to add one, the cadence rationale) is in
`docs/knowledge base/09_TESTING_STANDARDS.md` — do not restate it here.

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
`docs/knowledge base/00_PKB_GUIDE.md` in its knowledge base — the chat side reads
those copies, not the repo. The repo is authoritative. **Whenever you modify
either file, end your response with a clear, explicit reminder that the founder
must re-upload the changed file to the Project's knowledge base**, or the
chat-side copy will silently drift out of date.

## Change discipline
- No engine or spec change without an RFC recorded in the relevant file's
  Future/RFC register (per-file registers — no central ADR in v1). The Logging
  and Resilience specs carry the same frozen-contract discipline (format,
  levels, taxonomy, error codes, recovery rules) as the engine specs.
- If a request conflicts with these standards, **explain the trade-off before
  proceeding** — never silently violate them. These standards hold for the
  whole project unless the founder says otherwise.