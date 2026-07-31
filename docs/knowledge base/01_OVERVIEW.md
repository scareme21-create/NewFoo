# 01 — Overview

**What Ghar (Foo' Foo') is.** A taste-and-indulgence-first Indian meal
recommendation app (iOS + Android). It removes the daily "what's for dinner?"
decision by recommending a *decision dish* (the variable hero) per slot; staples
(roti/rice) are editable defaults, never recommended.

**Target users.** Mothers, young couples, couples with kids, flatmates, full/joint
families, and households with dietary restrictions (veg/Jain/vegan/allergen).

**Major capabilities**
- **Onboarding** — a 5-screen flow that captures the household profile the engine
  needs (household, location, diet, health, lifestyle). See `04_FEATURE_CATALOG`.
- **Recommendation engine (`ghar_re/`, frozen)** — deterministic: identical
  profile + context ⇒ identical output. Derives θ from answers, applies hard
  safety filters, scores and assembles ranked plates. Behaviour is defined by the
  frozen specs, not by code.
- **API (`ghar_api/`, FastAPI)** — `/v1/onboarding` (persist profile + θ),
  `/v1/recommend`, `/v1/explain`, `/v1/feedback`. Bridges the app and the engine.
- **Plan experience** *(not built yet)* — the ranked daily/weekly plates with
  per-card actions (Why / Love / Don't like / Similar / Replace / Never).

**Authoritative specifications (frozen — never duplicated here).** In
`Code/docs/Repo Docs/` (see CLAUDE.md → Source of truth for exact paths): RE Core
Spine, Derivation D1–D7, Knowledge Base v0.2, locked catalogue, config YAMLs,
execution roadmap. Onboarding contract reconciliation: `Code/RFCs/RFC-ONBOARD-001`.

**This PKB documents the *implementation*** — how the code realises those specs.
It must never restate or paraphrase them.
