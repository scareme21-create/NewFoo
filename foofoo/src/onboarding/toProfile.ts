/**
 * Onboarding answers -> the `/v1/onboarding` `profile` payload (the Q1..Q15 dict the
 * endpoint's normalize_onboarding + derive_theta consume). ONE place that resolves
 * every "mapped at submit" decision the screens deferred, so the eventual submit is
 * just `postJson('/v1/onboarding', { user_id, profile: toProfilePayload(answers) })`.
 *
 * Field names/tokens verified against ghar_api/app/onboarding.py + ghar_re/profile.py.
 * UI-only tokens ('none'/'others') are stripped; free text is kept under *_other for
 * storage only (COLLECT-ONLY — the engine can't enforce free-text allergies).
 *
 * ⚠ THREE PROPOSED MAPPINGS awaiting founder confirmation (flagged inline):
 *   1. meat PREFERENCE -> meat_exclusions (invert: exclude the meats NOT preferred)
 *   2. eat-out cadence -> eat_out_per_week number
 *   3. cooking objective: plain-language options -> frozen §S3 engine tokens, plus a
 *      collect-only `wants_discovery` flag (engine-inert in v1; confirm name/behaviour)
 */
import type { OnboardingAnswers } from './OnboardingContext';

// [PROPOSED] eat-out cadence -> approximate meals eaten out per week (derive_theta reads
// a number `eat_out_per_week`). Confirm the numbers.
const EAT_OUT_PER_WEEK: Record<string, number> = {
  rarely: 0.5,
  weekly: 1,
  few_weekly: 3,
  daily: 7,
};

export function toProfilePayload(a: OnboardingAnswers): Record<string, unknown> {
  const p: Record<string, unknown> = {};

  // --- Screen 1: household ---
  if (a.householdType) p.household_type = a.householdType;
  // Single skips the earner question; backend floors earners to 1 (onboarding.py §GAP3).
  if (a.householdType !== 'single' && a.workingProfessionals != null) p.earners = a.workingProfessionals;

  // --- Screen 2: location ---
  if (a.homeState) p.home_state = a.homeState;
  if (a.location?.state) {
    p.location = { state: a.location.state, city: a.location.city, city_tier: a.location.cityTier };
  } // else omit -> backend falls back to home_state (onboarding.py §GAP5)

  // --- Screen 3: diet + follow-ups ---
  if (a.diet) p.diet = a.diet; // 5-value token; endpoint maps jain/vegan to veg + flags
  // Meat is a PREFERENCE, not an exclusion (founder ruling). The v1 engine only has a
  // HARD `meat_exclusions` filter and no soft-preference mechanism, so populating it from
  // a preference would over-restrict ("prefer chicken" must not hard-ban mutton). v1: keep
  // as COLLECT-ONLY (stored, engine-inert), like Jain elements. [DECISION to confirm:
  // Option A = collect-only (this); Option B = invert prefs into hard meat_exclusions.]
  if (a.diet === 'non_veg' && a.meatPreferences.length && !a.meatPreferences.includes('any')) {
    p.meat_preferences = a.meatPreferences;
  }
  if (a.vegDays.length) p.veg_days = a.vegDays;
  if (a.jainExclusions.length) p.jain_exclusions = a.jainExclusions; // collect-only in v1

  // --- Screen 4: health (drop UI-only none/others; keep free text for storage) ---
  const allergens = a.allergens.filter((x) => x !== 'none' && x !== 'others');
  if (allergens.length) p.allergens = allergens; // live allergen slugs (safety filter)
  if (a.allergensOther.trim()) p.allergens_other = a.allergensOther.trim(); // COLLECT-ONLY, not enforced
  const medical = a.medicalConditions.filter((x) => x !== 'none' && x !== 'others');
  if (medical.length) p.medical_conditions = medical; // collect-only/inert in v1
  if (a.medicalConditionsOther.trim()) p.medical_conditions_other = a.medicalConditionsOther.trim();

  // --- Screen 5: last details (skippable) ---
  // Age tokens ('18-25', '60+', '0-2', …) feed onboarding.py's band logic directly.
  if (a.ageSingle) p.age = a.ageSingle;
  if (a.ageEldest) p.age_eldest = a.ageEldest;
  if (a.ageYoungest) p.age_youngest = a.ageYoungest;
  if (a.whoCooks) p.who_cooks = a.whoCooks; // self|family|hired_cook|order_in
  if (a.eatOutFrequency && a.eatOutFrequency in EAT_OUT_PER_WEEK) {
    p.eat_out_per_week = EAT_OUT_PER_WEEK[a.eatOutFrequency];
  }
  // Screen-5 plain-language objective -> engine token. gamma (q15_weights.yaml, FROZEN §S3)
  // supports exactly awesome_taste / healthy_living / into_fitness / protein_calculator;
  // skip or unknown -> awesome_taste (derive_theta's default). 'discover' is NOT an engine
  // objective: v1 discovery is gated (assemble-7's disc_cap floors to 0), so it resolves to
  // the neutral awesome_taste and instead sets a COLLECT-ONLY `wants_discovery` flag — stored,
  // engine-inert in v1 — so the post-gate discovery trigger can honour stated intent once we
  // have enough data. [PROPOSED] confirm `wants_discovery` name/shape with backend before use.
  const OBJECTIVE_MAP: Record<string, { objective: string; wants_discovery?: boolean }> = {
    tasty: { objective: 'awesome_taste' },
    healthy: { objective: 'healthy_living' },
    discover: { objective: 'awesome_taste', wants_discovery: true },
    into_fitness: { objective: 'into_fitness' },
  };
  const obj = a.cookingObjective ? OBJECTIVE_MAP[a.cookingObjective] : undefined;
  p.objective = obj?.objective ?? 'awesome_taste';
  if (obj?.wants_discovery) p.wants_discovery = true; // COLLECT-ONLY in v1

  return p;
}
