/**
 * Onboarding Screen 3 — "What kind of meals do you enjoy?" (HANDOVER §5, mockup p9).
 *
 * Diet is the single most important answer — it anchors every recommendation as a
 * hard filter. One of five choices, stored as the canonical 5-value token the
 * endpoint accepts (jain/vegan are mapped to veg + flags server-side, not here —
 * RFC-ONBOARD-001 §3).
 *
 * Conditional follow-ups (HANDOVER §5 / §5A):
 *   - Veg / Vegan  → none
 *   - Jain         → restricted elements (COLLECT-ONLY in v1 — engine uses the
 *                    strict jain flag; these per-element picks are stored, not applied)
 *   - Non-Veg      → meat PREFERENCES (a preference, not an exclusion — founder
 *                    ruling) + veg-only days
 *   - Eggetarian   → veg-only days
 * Veg-only days shown under Non-Veg and Eggetarian write the SAME vegDays field.
 * "Any" in meat preferences is exclusive with the specific meats.
 *
 * Diet is required to continue; all follow-ups are optional. Changing diet clears
 * follow-ups so a stale pick from a previous diet can't leak through.
 *
 * Layout: diet cards are a 2-column grid (compact, so a follow-up is visible
 * without much scrolling), and when a follow-up appears we auto-scroll to it.
 */
import { useRef } from 'react';
import {
  type LayoutChangeEvent, Pressable, ScrollView, StyleSheet, Text, View,
} from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/theme';
import { useOnboarding, type DietChoice } from '@/onboarding/OnboardingContext';
import { StepHeader } from '@/onboarding/OnboardingHeader';

type Option = { value: string; label: string };

// Diet cards. `tone` is the small indicator dot, mapped to existing palette
// tokens (plant diets → green, eggetarian → gold, non-veg → terracotta) so we add
// no off-brand colours. Resolved against the theme at render (see DietCard).
type DietToneKey = 'plant' | 'egg' | 'meat';
type DietOption = { value: DietChoice; title: string; subtitle: string; tone: DietToneKey };

const DIETS: DietOption[] = [
  { value: 'veg', title: 'Vegetarian', subtitle: 'No meat, no egg', tone: 'plant' },
  { value: 'eggetarian', title: 'Eggetarian', subtitle: 'Veg + eggs only', tone: 'egg' },
  { value: 'non_veg', title: 'Non-Vegetarian', subtitle: 'Meat & poultry', tone: 'meat' },
  { value: 'jain', title: 'Jain', subtitle: 'Strict veg, no root', tone: 'plant' },
  { value: 'vegan', title: 'Vegan', subtitle: 'No animal products', tone: 'plant' },
];

const JAIN_ELEMENTS: Option[] = [
  { value: 'potato', label: 'Potato' },
  { value: 'onion', label: 'Onion' },
  { value: 'garlic', label: 'Garlic' },
  { value: 'mushroom', label: 'Mushroom' },
  { value: 'radish', label: 'Radish' },
  { value: 'all_root', label: 'All Root Veggies' },
];

const MEATS: Option[] = [
  { value: 'chicken', label: 'Chicken' },
  { value: 'mutton', label: 'Mutton' },
  { value: 'fish', label: 'Fish' },
  { value: 'other_seafood', label: 'Other Seafood' },
  { value: 'pork', label: 'Pork' },
  { value: 'any', label: 'Any' },
];

const DAYS: Option[] = [
  { value: 'monday', label: 'Mon' },
  { value: 'tuesday', label: 'Tue' },
  { value: 'wednesday', label: 'Wed' },
  { value: 'thursday', label: 'Thu' },
  { value: 'friday', label: 'Fri' },
  { value: 'saturday', label: 'Sat' },
  { value: 'sunday', label: 'Sun' },
];

function hasFollowUp(diet: DietChoice | null): boolean {
  return diet === 'jain' || diet === 'non_veg' || diet === 'eggetarian';
}

export default function OnboardingStep3() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers, setAnswers } = useOnboarding();

  const diet = answers.diet;
  const canContinue = diet !== null;

  // Auto-scroll: remember the follow-up block's Y, and scroll to it the first time
  // it lays out after a diet with a follow-up is picked (not on later chip taps).
  const scrollRef = useRef<ScrollView>(null);
  const scrollPending = useRef(false);

  function selectDiet(value: DietChoice) {
    // New diet → clear all follow-ups (their relevance depends on the diet).
    setAnswers({ diet: value, jainExclusions: [], meatPreferences: [], vegDays: [] });
    scrollPending.current = hasFollowUp(value);
  }

  function onFollowUpLayout(e: LayoutChangeEvent) {
    if (!scrollPending.current) return;
    scrollPending.current = false;
    const y = Math.max(e.nativeEvent.layout.y - 12, 0);
    scrollRef.current?.scrollTo({ y, animated: true });
  }

  // Plain add/remove toggle for a multi-select field.
  function toggle(field: 'jainExclusions' | 'vegDays', value: string) {
    const cur = answers[field];
    setAnswers({ [field]: cur.includes(value) ? cur.filter((v) => v !== value) : [...cur, value] });
  }

  // Meat preferences: "Any" is exclusive with the specific meats.
  function toggleMeat(value: string) {
    const cur = answers.meatPreferences;
    if (value === 'any') {
      setAnswers({ meatPreferences: cur.includes('any') ? [] : ['any'] });
      return;
    }
    const without = cur.filter((v) => v !== 'any');
    setAnswers({ meatPreferences: without.includes(value) ? without.filter((v) => v !== value) : [...without, value] });
  }

  function handleContinue() {
    if (!canContinue) return;
    // Screen 4 isn't built yet — Continue stays inert until it exists (same
    // forward-reference pattern as earlier screens). Repoint to step-4 then.
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      <StepHeader current={3} total={5} />

      <ScrollView ref={scrollRef} style={styles.scroll} contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            STEP 3 — DIET
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            What kind of meals{'\n'}do you enjoy?
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Your diet type anchors every recommendation we make.
          </Text>

          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            CHOOSE YOUR DIET
          </Text>
          <View style={styles.grid}>
            {DIETS.map((opt) => (
              <DietCard key={opt.value} option={opt} selected={diet === opt.value} onPress={() => selectDiet(opt.value)} />
            ))}
          </View>

          {/* --- Conditional follow-ups (auto-scrolled into view on appear) --- */}
          <View onLayout={onFollowUpLayout}>
            {diet === 'jain' ? (
              <FollowUp label="ANYTHING YOU AVOID?" hint="Helps us tailor Jain-friendly meals.">
                <ChipGroup options={JAIN_ELEMENTS} selected={answers.jainExclusions} onToggle={(v) => toggle('jainExclusions', v)} />
              </FollowUp>
            ) : null}

            {diet === 'non_veg' ? (
              <>
                <FollowUp label="MEAT PREFERENCES" hint="Pick what you enjoy, or “Any”.">
                  <ChipGroup options={MEATS} selected={answers.meatPreferences} onToggle={toggleMeat} />
                </FollowUp>
                <FollowUp label="ANY VEG-ONLY DAYS?" hint="We’ll keep these days fully vegetarian.">
                  <ChipGroup options={DAYS} selected={answers.vegDays} onToggle={(v) => toggle('vegDays', v)} />
                </FollowUp>
              </>
            ) : null}

            {diet === 'eggetarian' ? (
              <FollowUp label="ANY VEG-ONLY DAYS?" hint="We’ll keep these days fully vegetarian.">
                <ChipGroup options={DAYS} selected={answers.vegDays} onToggle={(v) => toggle('vegDays', v)} />
              </FollowUp>
            ) : null}
          </View>
        </Animated.View>
      </ScrollView>

      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Pressable
          disabled={!canContinue}
          onPress={handleContinue}
          style={({ pressed }) => [
            styles.button,
            { backgroundColor: canContinue ? t.colors.selected : t.colors.disabled, opacity: pressed && canContinue ? 0.9 : 1 },
          ]}>
          <Text
            style={[styles.buttonLabel, {
              fontFamily: t.fonts.bodySemiBold,
              color: canContinue ? t.colors.onSelected : t.colors.onDisabled,
            }]}>
            Continue  →
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

/** Compact 2-column diet card. Selected = near-black + terracotta check. */
function DietCard({ option, selected, onPress }: { option: DietOption; selected: boolean; onPress: () => void }) {
  const t = useTheme();
  const toneColor =
    option.tone === 'plant' ? t.colors.success : option.tone === 'egg' ? t.colors.accent : t.colors.primary;
  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        styles.dietCard,
        {
          backgroundColor: selected ? t.colors.selected : t.colors.surface,
          borderColor: selected ? t.colors.selected : t.colors.border,
          opacity: pressed ? 0.94 : 1,
        },
      ]}>
      {selected ? (
        <View style={[styles.check, { backgroundColor: t.colors.check }]}>
          <Text style={[styles.checkMark, { color: t.colors.onSelected }]}>✓</Text>
        </View>
      ) : null}
      <View style={[styles.dietDot, { backgroundColor: toneColor }]} />
      <Text style={[styles.dietTitle, { color: selected ? t.colors.onSelected : t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
        {option.title}
      </Text>
      <Text
        style={[styles.dietSub, {
          color: selected ? t.colors.onSelected : t.colors.textSecondary,
          fontFamily: t.fonts.body,
          opacity: selected ? 0.8 : 1,
        }]}>
        {option.subtitle}
      </Text>
    </Pressable>
  );
}

/** A labelled follow-up block that fades in below the diet cards. */
function FollowUp({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  const t = useTheme();
  return (
    <Animated.View entering={FadeIn.duration(300)}>
      <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>{label}</Text>
      {hint ? <Text style={[styles.hint, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>{hint}</Text> : null}
      {children}
    </Animated.View>
  );
}

/** Wrapping multi-select pills. Selected = near-black fill. */
function ChipGroup({ options, selected, onToggle }: { options: Option[]; selected: string[]; onToggle: (v: string) => void }) {
  const t = useTheme();
  return (
    <View style={styles.chips}>
      {options.map((opt) => {
        const on = selected.includes(opt.value);
        return (
          <Pressable
            key={opt.value}
            onPress={() => onToggle(opt.value)}
            style={({ pressed }) => [
              styles.chip,
              {
                backgroundColor: on ? t.colors.selected : t.colors.surface,
                borderColor: on ? t.colors.selected : t.colors.border,
                opacity: pressed ? 0.9 : 1,
              },
            ]}>
            <Text style={[styles.chipLabel, { color: on ? t.colors.onSelected : t.colors.text, fontFamily: on ? t.fonts.bodySemiBold : t.fonts.body }]}>
              {opt.label}
            </Text>
          </Pressable>
        );
      })}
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

  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' },
  dietCard: {
    width: '48%', minHeight: 92, borderRadius: 16, borderWidth: 1,
    paddingVertical: 14, paddingHorizontal: 14, marginBottom: 12, justifyContent: 'center',
  },
  dietDot: { width: 10, height: 10, borderRadius: 5, marginBottom: 10 },
  dietTitle: { fontSize: 15, lineHeight: 19 },
  dietSub: { fontSize: 12, lineHeight: 16, marginTop: 3 },
  check: { position: 'absolute', top: 10, right: 10, width: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  checkMark: { fontSize: 12, lineHeight: 14 },

  chips: { flexDirection: 'row', flexWrap: 'wrap' },
  chip: { borderRadius: 22, borderWidth: 1, paddingVertical: 10, paddingHorizontal: 16, marginRight: 10, marginBottom: 10 },
  chipLabel: { fontSize: 14, lineHeight: 18 },

  footer: { paddingTop: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
