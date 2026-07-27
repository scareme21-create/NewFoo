/**
 * Onboarding Screen 4 — "Any health-related things I should know?" (HANDOVER §5).
 *
 * Two multi-selects, each with an "Others" chip that reveals a free-text box:
 *
 *   - Allergies (SAFETY-CRITICAL). Selected chips become hard exclusions in the
 *     engine's A3 filter. The chip tokens ARE the live allergen-table slugs
 *     (peanuts/dairy/gluten/soy/sesame/shellfish) — confirmed against the seed
 *     source (ingredients_v5 → seed_ghar.py) and the engine's passing validation.
 *     ⚠ Note "peanuts" is plural: the 031 migration's "peanut" is an orphan the
 *     catalogue never references (see PKB 06_DECISIONS). No "None" — leaving it
 *     empty means no allergies.
 *   - Medical conditions. COLLECT-ONLY / inert in v1 — no engine logic (HANDOVER
 *     §2B). PROVISIONAL option list. No "None" (the screen is skippable).
 *
 * ⚠ FREE-TEXT ("Others"): the engine can only filter the known catalogue allergen
 * tokens, so anything typed here is COLLECT-ONLY and NOT enforced in v1. A typed
 * allergy will NOT filter dishes — a pre-launch safety item to resolve (map common
 * free-text to tokens, or warn the user). Stored in allergensOther / medicalConditionsOther.
 *
 * Nothing is required here; Continue is always enabled (§5A).
 */
import { useRef, useState } from 'react';
import { Keyboard, KeyboardAvoidingView, type LayoutChangeEvent, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';
import { useOnboarding } from '@/onboarding/OnboardingContext';
import { StepHeader } from '@/onboarding/OnboardingHeader';
import { ChipGroup, type ChipOption } from '@/onboarding/OnboardingChips';

// SAFETY-CRITICAL: these tokens are the live allergen-table slugs (see header note).
const ALLERGENS: ChipOption[] = [
  { value: 'peanuts', label: 'Peanut' },
  { value: 'dairy', label: 'Dairy' },
  { value: 'gluten', label: 'Gluten' },
  { value: 'soy', label: 'Soy' },
  { value: 'sesame', label: 'Sesame' },
  { value: 'shellfish', label: 'Shellfish' },
  { value: 'others', label: 'Others' },
];

// PROVISIONAL — pending founder confirmation. Collect-only / inert in v1.
const MEDICAL_CONDITIONS: ChipOption[] = [
  { value: 'diabetes', label: 'Diabetes' },
  { value: 'hypertension', label: 'High blood pressure' },
  { value: 'high_cholesterol', label: 'High cholesterol' },
  { value: 'thyroid', label: 'Thyroid' },
  { value: 'pcos', label: 'PCOS / PCOD' },
  { value: 'acidity', label: 'Acidity / GERD' },
  { value: 'heart', label: 'Heart condition' },
  { value: 'kidney', label: 'Kidney condition' },
  { value: 'others', label: 'Others' },
];

export default function OnboardingStep4() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers, setAnswers } = useOnboarding();

  // Auto-scroll: when "Others" is turned on, reveal its text box (which can sit
  // below the fold — the reported issue with medical conditions).
  const scrollRef = useRef<ScrollView>(null);
  const pendingScroll = useRef<string | null>(null);

  // Plain multi-select toggle (no "None" — the whole screen is skippable, so
  // selecting nothing IS "none"). Turning "Others" off clears its free text.
  function toggleOption(
    field: 'allergens' | 'medicalConditions',
    otherField: 'allergensOther' | 'medicalConditionsOther',
    value: string,
  ) {
    const cur = answers[field];
    const on = cur.includes(value);
    const next = on ? cur.filter((v) => v !== value) : [...cur, value];
    if (value === 'others' && !on) pendingScroll.current = field;  // turning ON -> scroll to the box
    setAnswers({ [field]: next, ...(value === 'others' && on ? { [otherField]: '' } : {}) });
  }

  // Fires when an "Others" box mounts; scrolls so its question + box are visible.
  function onOtherLayout(field: string, e: LayoutChangeEvent) {
    if (pendingScroll.current !== field) return;
    pendingScroll.current = null;
    const y = Math.max(e.nativeEvent.layout.y - 120, 0);  // keep the label + chips above in view
    scrollRef.current?.scrollTo({ y, animated: true });
  }

  // Selecting "Others" requires its free-text — block Continue and flag the empty box.
  const allergensOtherMissing = answers.allergens.includes('others') && !answers.allergensOther.trim();
  const medicalOtherMissing = answers.medicalConditions.includes('others') && !answers.medicalConditionsOther.trim();
  const [attemptedContinue, setAttemptedContinue] = useState(false);

  function handleContinue() {
    if (allergensOtherMissing || medicalOtherMissing) {
      setAttemptedContinue(true);
      Keyboard.dismiss();
      scrollRef.current?.scrollToEnd({ animated: true });
      return;
    }
    router.push('/onboarding/step-5');
  }

  return (
    <KeyboardAvoidingView
      style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <StepHeader current={4} total={5} />

      <ScrollView
        ref={scrollRef}
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            STEP 4 — HEALTH
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            Any health-related{'\n'}things I should know?
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            A couple of safety details before we finish. Leave anything blank if it doesn&apos;t apply.
          </Text>

          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            ALLERGIES
          </Text>
          <Text style={[styles.hint, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            We&apos;ll never recommend a dish containing these.
          </Text>
          <ChipGroup options={ALLERGENS} selected={answers.allergens} onToggle={(v) => toggleOption('allergens', 'allergensOther', v)} />
          {answers.allergens.includes('others') ? (
            <OtherInput
              value={answers.allergensOther}
              onChangeText={(v) => setAnswers({ allergensOther: v })}
              placeholder="Tell us what you're allergic to"
              onLayout={(e) => onOtherLayout('allergens', e)}
              onFocus={() => scrollRef.current?.scrollToEnd({ animated: true })}
              error={attemptedContinue && allergensOtherMissing}
              errorText="Please tell us, or unselect “Others”."
            />
          ) : null}

          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            MEDICAL CONDITIONS
          </Text>
          <Text style={[styles.hint, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Optional — you can skip this.
          </Text>
          <ChipGroup options={MEDICAL_CONDITIONS} selected={answers.medicalConditions} onToggle={(v) => toggleOption('medicalConditions', 'medicalConditionsOther', v)} />
          {answers.medicalConditions.includes('others') ? (
            <OtherInput
              value={answers.medicalConditionsOther}
              onChangeText={(v) => setAnswers({ medicalConditionsOther: v })}
              placeholder="Tell us about your condition"
              onLayout={(e) => onOtherLayout('medicalConditions', e)}
              onFocus={() => scrollRef.current?.scrollToEnd({ animated: true })}
              error={attemptedContinue && medicalOtherMissing}
              errorText="Please tell us, or unselect “Others”."
            />
          ) : null}
        </Animated.View>
      </ScrollView>

      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Pressable
          onPress={handleContinue}
          style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
          <Text style={[styles.buttonLabel, { fontFamily: t.fonts.bodySemiBold, color: t.colors.onSelected }]}>
            Continue  →
          </Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

/** Free-text box revealed by an "Others" chip. Required once "Others" is on. */
function OtherInput({ value, onChangeText, placeholder, onLayout, onFocus, error, errorText }: {
  value: string; onChangeText: (v: string) => void; placeholder: string;
  onLayout?: (e: LayoutChangeEvent) => void; onFocus?: () => void;
  error?: boolean; errorText?: string;
}) {
  const t = useTheme();
  return (
    <Animated.View entering={FadeIn.duration(250)} onLayout={onLayout}>
      <TextInput
        value={value}
        onChangeText={onChangeText}
        onFocus={onFocus}
        placeholder={placeholder}
        placeholderTextColor={t.colors.textSecondary}
        multiline
        style={[styles.otherInput, { backgroundColor: t.colors.surface, borderColor: error ? t.colors.primary : t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
      />
      {error && errorText ? (
        <Text style={[styles.errorText, { color: t.colors.primary, fontFamily: t.fonts.bodyMedium }]}>{errorText}</Text>
      ) : null}
    </Animated.View>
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

  otherInput: {
    minHeight: 52, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16, paddingTop: 14, paddingBottom: 14,
    fontSize: 16, marginTop: 4,
  },
  errorText: { fontSize: 13, lineHeight: 18, marginTop: 6 },

  footer: { paddingTop: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
