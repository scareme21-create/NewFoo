# Project Knowledge Base (PKB) — Guide

The PKB lets any new developer, product owner, business stakeholder, or future
AI assistant understand Ghar's *implementation* without reading old chats. It
always reflects the current state of the code and evolves with it.

## Core principle
The PKB is **implementation documentation, not the product specification.** It
must never duplicate or paraphrase the frozen specs (RE Core Spine, D1–D7,
Knowledge Base, catalogue, config specs). It *references* them and explains how
the code relates to them. If the implementation differs from a frozen spec,
**report the discrepancy — do not silently document the divergence.**

## Location
Lives in the code repo at `Ghar/Code/docs/knowledge base/` (folder name has a
space, not an underscore — that is the real path), so it updates in the same
commit as the code it describes. Frozen specs live at `Ghar/Code/docs/Repo Docs/`
(consolidated 2026-07-31 from the old sibling repo `Ghar/Repo/Docs/`).

## Project-knowledge sync
A copy of this file lives in the Claude.ai Project's knowledge base; the repo is
authoritative. After this file changes, re-upload it there so the chat-side copy
doesn't drift. CLAUDE.md instructs Claude Code to flag this on every change.

## The documents (create when earned — no placeholders)

**01_OVERVIEW.md** — purpose, target users, major capabilities, a high-level
system sketch, and links to the authoritative specs. Short; changes rarely.

**02_TECH_STACK.md** — each technology: name, purpose, and *why it was chosen*
(with alternatives only where a real decision was made). Frontend, API, DB,
storage, images, builds, hosting, testing. Changes rarely.

**03_GETTING_STARTED.md** — prerequisites, install, config, running locally
(`./start.sh`), running tests, DB setup, EAS dev build, common troubleshooting.
A new developer should get the app running from this alone.

**04_FEATURE_CATALOG.md** — the heart. One entry per implemented feature:
business purpose, status, related APIs, DB tables, services, frontend
components, config keys, dependencies, the spec it implements, and the files
that implement it. Organised **by feature**.

**05_FILE_INDEX.md** — the same information organised **by file**, for the
"if I touch file A, what breaks?" lookup: file path, purpose, layer
(API / service / engine / DB / UI / config), feature(s) it impacts, and key
dependencies. **No change dates or change summaries — git owns those.**

**06_DECISIONS.md** — concise summaries of significant *implementation*
decisions and the reasoning that led to them (including the useful parts of
Claude conversations): problem, options considered, decision, rationale, impact.
Do **not** paste whole chats, and do **not** repeat decisions already captured
in a spec or an RFC — link to the `Code/RFCs/` entry instead.

**07_TROUBLESHOOTING.md** *(create when earned, not today)* — operational
knowledge that is neither spec, feature, nor architecture: recurring setup and
environment problems and their fixes (e.g. "grey screen after Expo upgrade →
`npx expo start --clear`", failed Supabase migration causes). The first real
entry earns the file.

## Deliberately NOT maintained here (already a source of truth elsewhere)
- **Configuration reference** → `config/README.md` + the YAML comments. Link to it.
- **Change history** → git + the FooFoo index tags. Note milestones at releases only.
- **Decision/ADR log** → the per-file RFC/Future registers and `Code/RFCs/`.
- **Module-dependency diagrams** → deferred; the recommendation/request flow is
  in the frozen spine. Add only if a diagram genuinely earns its place.

## Maintenance rules
- Update the PKB whenever an implementation change affects its content. A task
  is not complete until the relevant PKB documents have been updated. The
  cadence follows **meaningful implementation changes, not individual commits.**
- No duplicate information across PKB docs — cross-reference instead.
- Concise and structured over long prose; readable by non-technical stakeholders.
- No placeholder or empty documents; create a doc only when it has real content.