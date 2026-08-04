/**
 * Onboarding state — the shared answer bag for the 5-screen flow.
 *
 * WHY a Context (not router params): the founder's flow accumulates answers
 * across Screens 1–5 and submits ONCE at the end (see HANDOVER §4). Passing a
 * growing payload screen-to-screen via params would be brittle; instead every
 * screen reads/writes this one store, and the final screen submits it.
 *
 * WHAT it holds: UI-level selections named to line up with the backend
 * `/v1/onboarding` profile keys confirmed in ghar_api/app/onboarding.py +
 * ghar_re/profile.py. A few fields deliberately stay in UI form here and are
 * mapped to their engine key at SUBMIT time (documented per field), because the
 * mapping is a decision, not a rename:
 *   - meatPreferences  -> the meats the user PREFERS. This is a PREFERENCE, not
 *                          an exclusion (founder ruling 2026-07-23). How it feeds
 *                          the engine is settled at submit-wiring, NOT assumed here.
 *   - eatOutFrequency  -> eat_out_per_week  (cadence label -> number)
 *   - cookingObjective -> objective         (skip defaults to 'awesome_taste')
 *
 * v1 collect-only fields (stored, engine-inert — see RFC-ONBOARD-001 §3 GAP 2
 * and HANDOVER §2B): jainExclusions, medicalConditions. We keep them so the
 * data is captured, but must not imply they filter/personalise yet.
 */
import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';

// Screen 1 — engine `household_type` values (label→enum locked in HANDOVER §5).
export type HouseholdType =
  | 'single'
  | 'couple'
  | 'couple_kids'
  | 'couple_kids_parents'
  | 'joint'
  | 'flatmates';

// Screen 3 — the 5 first-class diet choices. The endpoint accepts all five
// directly and maps jain/vegan to veg + flags server-side (RFC-ONBOARD-001 §3).
export type DietChoice = 'veg' | 'eggetarian' | 'non_veg' | 'jain' | 'vegan';

export type OnboardingAnswers = {
  // Screen 1 — "Who lives in your home?"
  householdType: HouseholdType | null;
  workingProfessionals: number | null; // "3 or more" stores 3 (HANDOVER §5)

  // Screen 2 — "Where are you based?"
  homeState: string | null;
  // From "Share my location" (skippable). null = skipped -> backend falls back
  // to homeState for tier/region (RFC-ONBOARD-001 §3 GAP 5). city_tier is resolved
  // server-side from state/city (item 25, ghar_re/city_tier.py) -- not collected here.
  location: { state?: string; city?: string } | null;

  // Screen 3 — "What kind of meals do you enjoy?"
  diet: DietChoice | null;
  jainExclusions: string[]; // COLLECT-ONLY in v1 (engine uses strict jain flag)
  meatPreferences: string[]; // non-veg only; meats the user PREFERS (a preference, not an exclusion)
  vegDays: string[]; // ONE field, shared by non-veg + eggetarian (HANDOVER §5A)

  // Screen 4 — "Any health-related things I should know?"
  // allergens holds catalogue slugs (peanuts/dairy/gluten/soy/sesame/shellfish) plus
  // the UI-only token 'others'. Free-text under 'others' is COLLECT-ONLY: the engine
  // filters only known catalogue allergen tokens, so typed allergies are NOT enforced
  // in v1 (see PKB 06_DECISIONS). allergensOther carries that free text.
  allergens: string[];
  allergensOther: string;
  medicalConditions: string[]; // COLLECT-ONLY in v1 (no engine logic); may include 'others'
  medicalConditionsOther: string;

  // Screen 5 — "Last details about your home" (SKIPPABLE by design)
  // Single age range for single/couple/flatmates; eldest+youngest otherwise.
  ageSingle: string | null;
  ageEldest: string | null;
  ageYoungest: string | null;
  whoCooks: string | null; // self | family | hired_cook | order_in
  eatOutFrequency: string | null; // cadence label -> eat_out_per_week at submit
  cookingObjective: string | null; // skip -> 'awesome_taste' applied at submit
};

const INITIAL_ANSWERS: OnboardingAnswers = {
  householdType: null,
  workingProfessionals: null,
  homeState: null,
  location: null,
  diet: null,
  jainExclusions: [],
  meatPreferences: [],
  vegDays: [],
  allergens: [],
  allergensOther: '',
  medicalConditions: [],
  medicalConditionsOther: '',
  ageSingle: null,
  ageEldest: null,
  ageYoungest: null,
  whoCooks: null,
  eatOutFrequency: null,
  cookingObjective: null,
};

// Household types that ask eldest + youngest age ranges (vs a single range).
// Screen 5 uses this to branch the age question (HANDOVER §5 / §5A).
const SPLIT_AGE_HOUSEHOLDS: HouseholdType[] = [
  'couple_kids',
  'couple_kids_parents',
  'joint',
];

export function isSplitAgeHousehold(household: HouseholdType | null): boolean {
  return household != null && SPLIT_AGE_HOUSEHOLDS.includes(household);
}

type OnboardingContextValue = {
  answers: OnboardingAnswers;
  // Merge a partial update — each screen sets only the fields it owns.
  setAnswers: (patch: Partial<OnboardingAnswers>) => void;
  reset: () => void;
};

const OnboardingContext = createContext<OnboardingContextValue | null>(null);

export function OnboardingProvider({ children }: { children: React.ReactNode }) {
  const [answers, setAnswersState] = useState<OnboardingAnswers>(INITIAL_ANSWERS);

  const setAnswers = useCallback((patch: Partial<OnboardingAnswers>) => {
    setAnswersState((prev) => ({ ...prev, ...patch }));
  }, []);

  const reset = useCallback(() => setAnswersState(INITIAL_ANSWERS), []);

  const value = useMemo(
    () => ({ answers, setAnswers, reset }),
    [answers, setAnswers, reset],
  );

  return (
    <OnboardingContext.Provider value={value}>
      {children}
    </OnboardingContext.Provider>
  );
}

// Screens use this. Throws if used outside the provider so a mis-mounted screen
// fails loudly in dev rather than silently losing answers.
export function useOnboarding(): OnboardingContextValue {
  const ctx = useContext(OnboardingContext);
  if (!ctx) {
    throw new Error('useOnboarding must be used within an OnboardingProvider');
  }
  return ctx;
}
