/// <reference types="jest" />
/**
 * Unit tests for toProfilePayload — the onboarding-answers → /v1/onboarding profile mapper.
 * Pure function, no network/RN: fast, deterministic. Guards the "mapped at submit" rules
 * (objective tokens, collect-only meat, allergen stripping, eat-out cadence) that feed the
 * engine's θ derivation.
 */
import type { OnboardingAnswers } from '../OnboardingContext';
import { toProfilePayload } from '../toProfile';

/** A complete, empty OnboardingAnswers; override just the fields a case cares about. */
function base(overrides: Partial<OnboardingAnswers> = {}): OnboardingAnswers {
  return {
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
    ...overrides,
  };
}

describe('toProfilePayload — cooking objective (Q15)', () => {
  it('"tasty" → awesome_taste, no discovery flag', () => {
    const p = toProfilePayload(base({ cookingObjective: 'tasty' }));
    expect(p.objective).toBe('awesome_taste');
    expect(p.wants_discovery).toBeUndefined();
  });

  it('"healthy" → healthy_living', () => {
    expect(toProfilePayload(base({ cookingObjective: 'healthy' })).objective).toBe('healthy_living');
  });

  it('"into_fitness" → into_fitness', () => {
    expect(toProfilePayload(base({ cookingObjective: 'into_fitness' })).objective).toBe('into_fitness');
  });

  it('"discover" → neutral awesome_taste + collect-only wants_discovery (v1 discovery is gated)', () => {
    const p = toProfilePayload(base({ cookingObjective: 'discover' }));
    expect(p.objective).toBe('awesome_taste');
    expect(p.wants_discovery).toBe(true);
  });

  it('skip (null) → awesome_taste default, no discovery flag', () => {
    const p = toProfilePayload(base({ cookingObjective: null }));
    expect(p.objective).toBe('awesome_taste');
    expect(p.wants_discovery).toBeUndefined();
  });
});

describe('toProfilePayload — eat-out cadence → number', () => {
  it('maps each cadence label to eat_out_per_week', () => {
    expect(toProfilePayload(base({ eatOutFrequency: 'rarely' })).eat_out_per_week).toBe(0.5);
    expect(toProfilePayload(base({ eatOutFrequency: 'weekly' })).eat_out_per_week).toBe(1);
    expect(toProfilePayload(base({ eatOutFrequency: 'few_weekly' })).eat_out_per_week).toBe(3);
    expect(toProfilePayload(base({ eatOutFrequency: 'daily' })).eat_out_per_week).toBe(7);
  });

  it('omits eat_out_per_week when unset', () => {
    expect(toProfilePayload(base()).eat_out_per_week).toBeUndefined();
  });
});

describe('toProfilePayload — meat is collect-only (never a hard exclusion)', () => {
  it('stores meat_preferences and never meat_exclusions', () => {
    const p = toProfilePayload(base({ diet: 'non_veg', meatPreferences: ['chicken', 'mutton'] }));
    expect(p.meat_preferences).toEqual(['chicken', 'mutton']);
    expect(p.meat_exclusions).toBeUndefined();
  });

  it('drops the "any" sentinel', () => {
    const p = toProfilePayload(base({ diet: 'non_veg', meatPreferences: ['any'] }));
    expect(p.meat_preferences).toBeUndefined();
  });
});

describe('toProfilePayload — allergens strip UI-only tokens (safety)', () => {
  it('keeps real slugs, drops none/others, trims free text into allergens_other', () => {
    const p = toProfilePayload(base({ allergens: ['peanuts', 'none', 'others'], allergensOther: '  kiwi ' }));
    expect(p.allergens).toEqual(['peanuts']);
    expect(p.allergens_other).toBe('kiwi');
  });
});

describe('toProfilePayload — single household floors earners', () => {
  it('omits earners for a single household even if a count is set', () => {
    const p = toProfilePayload(base({ householdType: 'single', workingProfessionals: 2 }));
    expect(p.earners).toBeUndefined();
  });
});
