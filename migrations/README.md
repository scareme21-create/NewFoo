# Ghar — feature migrations (100+)

The **frozen architecture set (001–031)** lives with the production migration bundle
(`Docs/05-1 Production Migration/ghar_migrations/`) and is never renumbered or rewritten.

Per the locked numbering convention, **feature migrations start at 100+** and are
**additive only** (new columns/tables; no edits to frozen tables) — per the freeze/RFC rule.

| # | Migration | RFC | Notes |
|---|-----------|-----|-------|
| 100 | `100_onboarding_contract_reconciliation.sql` | RFC-ONBOARD-001 | Additive `user_profile` columns for the 5-screen onboarding contract. |

## Apply order
Run after 001–031, in filename order:
```bash
psql "$SUPABASE_DB_URL" -v ON_ERROR_STOP=1 -f 100_onboarding_contract_reconciliation.sql
```
All statements are `ADD COLUMN IF NOT EXISTS` / guarded constraint adds — safe to replay.
