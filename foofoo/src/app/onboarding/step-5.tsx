/**
 * Onboarding Screen 5 — "Last details about your home" (HANDOVER §5). SKIPPABLE
 * by design: nothing is required, both Skip and Continue advance (§5A).
 *
 * Collects (all single-select, tap again to clear):
 *   - Age. Branches on household (isSplitAgeHousehold): one range for
 *     single/couple/flatmates; else eldest + youngest ranges. The YOUNGEST band
 *     drives the weaning/toddler spice+texture floor — the one age hard filter —
 *     so when given it must flow through; skipping loses it (accepted, HANDOVER §5).
 *   - Who cooks · eat-out cadence · cooking objective (skip → Awesome Taste).
 *
 * Age value tokens are chosen to feed ghar_api/app/onboarding.py directly: "lo-hi"
 * ranges become their midpoint band and "60+" maps to the senior band. Who-cooks
 * tokens match derive_theta; eat-out cadence and objective are mapped to their
 * engine values at submit-wiring (deferred, like the other screens).
 */
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';
import { useOnboarding, isSplitAgeHousehold, type OnboardingAnswers } from '@/onboarding/OnboardingContext';
import { StepHeader } from '@/onboarding/OnboardingHeader';
import { ChipGroup, type ChipOption } from '@/onboarding/OnboardingChips';

const AGE_RANGES: ChipOption[] = [
  { value: '18-25', label: '18–25' },
  { value: '25-35', label: '25–35' },
  { value: '35-45', label: '35–45' },
  { value: '45-60', label: '45–60' },
  { value: '60+', label: '60+' },
];

// Youngest adds the child bands (0–2 drives the weaning floor).
const AGE_YOUNGEST: ChipOption[] = [
  { value: '0-2', label: '0–2' },
  { value: '2-5', label: '2–5' },
  { value: '5-12', label: '5–12' },
  { value: '12-18', label: '12–18' },
  ...AGE_RANGES,
];

const WHO_COOKS: ChipOption[] = [
  { value: 'self', label: 'Self' },
  { value: 'family', label: 'Family member' },
  { value: 'hired_cook', label: 'Hired cook' },
  { value: 'order_in', label: 'Order-in / tiffin' },
];

const EAT_OUT: ChipOption[] = [
  { value: 'rarely', label: 'Rarely' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'few_weekly', label: 'A few times a week' },
  { value: 'daily', label: 'Almost Daily' },
];

// Plain-language options (founder ruling 2026-07-24). UI-level values; toProfile.ts
// resolves each to a frozen §S3 engine objective token. 'discover' also sets a
// collect-only wants_discovery flag (v1 discovery is gated; see toProfile.ts).
const OBJECTIVES: ChipOption[] = [
  { value: 'tasty', label: 'To get tasty options' },
  { value: 'healthy', label: 'To get healthy options' },
  { value: 'discover', label: 'To discover' },
  { value: 'into_fitness', label: 'Into Fitness' },
];

// Single-select fields Screen 5 sets on the context.
type SingleField = 'ageSingle' | 'ageEldest' | 'ageYoungest' | 'whoCooks' | 'eatOutFrequency' | 'cookingObjective';

export default function OnboardingStep5() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers, setAnswers } = useOnboarding();
  const split = isSplitAgeHousehold(answers.householdType);

  // Single-select: tap sets the value, tap the same chip again clears it (all optional).
  function selectOne(field: SingleField, value: string) {
    setAnswers({ [field]: answers[field] === value ? null : value } as Partial<OnboardingAnswers>);
  }
  const sel = (field: SingleField) => {
    const v = answers[field];
    return v ? [v] : [];
  };

  function finish() {
    // Both Skip and Continue advance to the Final Dish intro ("curating") screen, which
    // then leads into the calibration grid. The /v1/onboarding submit is wired in the
    // integration pass, not here.
    router.push('/onboarding/final-dish-intro');
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      <StepHeader current={5} total={5} />

      <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            STEP 5 — LAST DETAILS
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            Last details{'\n'}about your home
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            All optional — skip anything you&apos;d rather not share. It just makes your plan sharper.
          </Text>

          {split ? (
            <>
              <Section label="ELDEST IN THE HOME">
                <ChipGroup options={AGE_RANGES} selected={sel('ageEldest')} onToggle={(v) => selectOne('ageEldest', v)} />
              </Section>
              <Section label="YOUNGEST IN THE HOME" hint="Helps us keep meals gentle enough for little ones.">
                <ChipGroup options={AGE_YOUNGEST} selected={sel('ageYoungest')} onToggle={(v) => selectOne('ageYoungest', v)} />
              </Section>
            </>
          ) : (
            <Section label="AGE GROUP">
              <ChipGroup options={AGE_RANGES} selected={sel('ageSingle')} onToggle={(v) => selectOne('ageSingle', v)} />
            </Section>
          )}

          <Section label="WHO COOKS?">
            <ChipGroup options={WHO_COOKS} selected={sel('whoCooks')} onToggle={(v) => selectOne('whoCooks', v)} />
          </Section>

          <Section label="HOW OFTEN DO YOU EAT OUT?">
            <ChipGroup options={EAT_OUT} selected={sel('eatOutFrequency')} onToggle={(v) => selectOne('eatOutFrequency', v)} />
          </Section>

          <Section label="WHAT ARE YOU COOKING FOR?" hint="Skip and we'll aim for awesome taste.">
            <ChipGroup options={OBJECTIVES} selected={sel('cookingObjective')} onToggle={(v) => selectOne('cookingObjective', v)} />
          </Section>
        </Animated.View>
      </ScrollView>

      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Pressable
          onPress={finish}
          style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
          <Text style={[styles.buttonLabel, { fontFamily: t.fonts.bodySemiBold, color: t.colors.onSelected }]}>
            Continue  →
          </Text>
        </Pressable>
        <Pressable onPress={finish} style={styles.skipWrap} hitSlop={8}>
          <Text style={[styles.skip, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>
            Skip for now
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

/** A labelled question block. */
function Section({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  const t = useTheme();
  return (
    <View>
      <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>{label}</Text>
      {hint ? <Text style={[styles.hint, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>{hint}</Text> : null}
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 24 },
  scroll: { flex: 1 },
  scrollContent: { paddingBottom: 16 },

  eyebrow: { fontSize: 12, letterSpacing: 1.2, marginBottom: 10 },
  title: { fontSize: 32, lineHeight: 38 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12 },
  sectionLabel: { fontSize: 12, letterSpacing: 1, marginTop: 28, marginBottom: 8 },
  hint: { fontSize: 14, lineHeight: 20, marginBottom: 12 },

  footer: { paddingTop: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
  skipWrap: { alignItems: 'center', marginTop: 12, paddingVertical: 6 },
  skip: { fontSize: 14 },
});
