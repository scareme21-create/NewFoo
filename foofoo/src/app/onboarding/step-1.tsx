/**
 * Onboarding Screen 1 — "Who lives in your home?" (HANDOVER §5, mockup 1-a/1-b).
 *
 * Collects two answers into the shared OnboardingContext:
 *   - householdType (6 cards; label→enum locked in HANDOVER §5)
 *   - workingProfessionals (conditional: hidden for `single`; {1,2} for couple &
 *     couple_kids; {1,2,3+} for the rest — "3 or more" stores 3, per §5)
 *
 * WHY drive selection straight from context (not local state): the context is the
 * single source of truth for the flow, so a value set here is already saved when
 * Continue navigates. Changing household clears the earner count, because the
 * valid option set depends on household and a stale pick could be out of range.
 *
 * Selected state = near-black card + terracotta check badge (HANDOVER §3), never a
 * coloured border. All colours/spacing/type come from useTheme() — nothing hardcoded.
 */
import { useMemo } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/theme';
import { useOnboarding, type HouseholdType } from '@/onboarding/OnboardingContext';

// The six household cards, in the mockup's 2-column reading order. Labels and the
// enum they map to are locked (HANDOVER §5 / §2B — note the "Multi-Gen" rename to
// "Couple, Kids & Parents"). `dots` describes the person-dot glyph (see PersonDots).
type HouseholdOption = {
  value: HouseholdType;
  title: string;
  subtitle: string;
  dots: DotKind[];
};

type DotKind = 'adult' | 'kid' | 'elder';

const HOUSEHOLDS: HouseholdOption[] = [
  { value: 'single', title: 'Just Me', subtitle: 'Solo', dots: ['adult'] },
  { value: 'couple', title: 'Couple', subtitle: 'Two adults', dots: ['adult', 'adult'] },
  { value: 'couple_kids', title: 'Couple + Kids', subtitle: 'Parents & children', dots: ['adult', 'adult', 'kid'] },
  { value: 'couple_kids_parents', title: 'Couple, Kids & Parents', subtitle: 'With elderly parents', dots: ['adult', 'adult', 'kid', 'elder'] },
  { value: 'flatmates', title: 'Flatmates', subtitle: 'Shared living', dots: ['adult', 'adult', 'adult'] },
  { value: 'joint', title: 'Full Family', subtitle: 'Joint family', dots: ['adult', 'adult', 'adult', 'kid'] },
];

// Working-professionals option set by household (HANDOVER §5). Empty = question hidden.
type EarnerOption = { value: number; display: string; label: string };

function earnerOptionsFor(household: HouseholdType | null): EarnerOption[] {
  if (household === null || household === 'single') return [];
  const one: EarnerOption = { value: 1, display: '1', label: 'person' };
  const two: EarnerOption = { value: 2, display: '2', label: 'people' };
  if (household === 'couple' || household === 'couple_kids') return [one, two];
  // couple_kids_parents / joint / flatmates: add "3 or more" — stored as 3.
  return [one, two, { value: 3, display: '3+', label: 'people' }];
}

export default function OnboardingStep1() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers, setAnswers } = useOnboarding();

  const household = answers.householdType;
  const earners = answers.workingProfessionals;
  const earnerOptions = useMemo(() => earnerOptionsFor(household), [household]);
  const askEarners = earnerOptions.length > 0;

  // Continue is valid once a household is chosen and (unless Single) an earner count.
  const canContinue = household !== null && (!askEarners || earners !== null);

  function selectHousehold(value: HouseholdType) {
    // Clear the earner count: its valid range depends on the new household.
    setAnswers({ householdType: value, workingProfessionals: null });
  }

  function handleContinue() {
    if (!canContinue) return;
    // Screen 2 isn't built yet, so Continue is intentionally inert for now — same
    // pattern as splash-2 (forward-references stay inert until the target exists).
    // Repoint to '/onboarding/step-2' when that screen lands.
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      {/* Progress — Screen 1 of 5. No Back control (first step). */}
      <StepProgress current={1} total={5} />

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            STEP 1 — YOUR HOME
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            Who lives{'\n'}in your home?
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Every recommendation adapts to your household&apos;s size, needs, and rhythm.
          </Text>

          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            SELECT YOUR HOUSEHOLD
          </Text>
          <View style={styles.grid}>
            {HOUSEHOLDS.map((opt) => {
              const selected = household === opt.value;
              return (
                <Pressable
                  key={opt.value}
                  onPress={() => selectHousehold(opt.value)}
                  style={({ pressed }) => [
                    styles.card,
                    {
                      backgroundColor: selected ? t.colors.selected : t.colors.surface,
                      borderColor: selected ? t.colors.selected : t.colors.border,
                      opacity: pressed ? 0.92 : 1,
                    },
                  ]}>
                  {selected ? (
                    <View style={[styles.check, { backgroundColor: t.colors.check }]}>
                      <Text style={[styles.checkMark, { color: t.colors.onSelected }]}>✓</Text>
                    </View>
                  ) : null}
                  <PersonDots kinds={opt.dots} selected={selected} />
                  <Text
                    style={[styles.cardTitle, {
                      color: selected ? t.colors.onSelected : t.colors.text,
                      fontFamily: t.fonts.bodySemiBold,
                    }]}>
                    {opt.title}
                  </Text>
                  <Text
                    style={[styles.cardSubtitle, {
                      color: selected ? t.colors.onSelected : t.colors.textSecondary,
                      fontFamily: t.fonts.body,
                      opacity: selected ? 0.8 : 1,
                    }]}>
                    {opt.subtitle}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          {askEarners ? (
            <Animated.View entering={FadeIn.duration(300)}>
              <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
                WORKING PROFESSIONALS IN YOUR HOME
              </Text>
              <View style={styles.earnerRow}>
                {earnerOptions.map((opt) => {
                  const selected = earners === opt.value;
                  return (
                    <Pressable
                      key={opt.value}
                      onPress={() => setAnswers({ workingProfessionals: opt.value })}
                      style={({ pressed }) => [
                        styles.earnerCard,
                        {
                          backgroundColor: selected ? t.colors.selected : t.colors.surface,
                          borderColor: selected ? t.colors.selected : t.colors.border,
                          opacity: pressed ? 0.92 : 1,
                        },
                      ]}>
                      <Text
                        style={[styles.earnerNumber, {
                          color: selected ? t.colors.onSelected : t.colors.heading,
                          fontFamily: t.fonts.headlineBold,
                        }]}>
                        {opt.display}
                      </Text>
                      <Text
                        style={[styles.earnerLabel, {
                          color: selected ? t.colors.onSelected : t.colors.textSecondary,
                          fontFamily: t.fonts.body,
                          opacity: selected ? 0.8 : 1,
                        }]}>
                        {opt.label}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
              <Text style={[styles.helper, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                We&apos;ll prioritise quick, practical meals around busy days.
              </Text>
            </Animated.View>
          ) : null}
        </Animated.View>
      </ScrollView>

      {/* Continue pinned at the bottom; disabled until the screen is valid. */}
      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Pressable
          disabled={!canContinue}
          onPress={handleContinue}
          style={({ pressed }) => [
            styles.button,
            {
              backgroundColor: canContinue ? t.colors.selected : t.colors.disabled,
              opacity: pressed && canContinue ? 0.9 : 1,
            },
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

/** Segmented "N of 5" progress. Completed/current segments filled near-black;
 *  the current one is wider, matching the mockup's emphasis. */
function StepProgress({ current, total }: { current: number; total: number }) {
  const t = useTheme();
  return (
    <View style={styles.progressRow}>
      {Array.from({ length: total }).map((_, i) => {
        const done = i < current;
        const isCurrent = i === current - 1;
        return (
          <View
            key={i}
            style={[
              styles.progressSeg,
              {
                width: isCurrent ? 24 : 14,
                backgroundColor: done ? t.colors.selected : t.colors.border,
              },
            ]}
          />
        );
      })}
      <Text style={[styles.progressText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
        {current} of {total}
      </Text>
    </View>
  );
}

/** The little "person-dot" household glyph. The first (hero) dot uses the accent
 *  colour; the rest are muted. Kids/elders render smaller so households read at a
 *  glance. Colours flip for legibility on a selected (near-black) card. */
function PersonDots({ kinds, selected }: { kinds: DotKind[]; selected: boolean }) {
  const t = useTheme();
  const sizeFor = (k: DotKind) => (k === 'kid' ? 6 : k === 'elder' ? 8 : 10);
  const heroColor = selected ? t.colors.accent : t.colors.primary;
  const restColor = selected ? t.colors.onSelected : t.colors.textSecondary;
  return (
    <View style={styles.dots}>
      {kinds.map((k, i) => {
        const size = sizeFor(k);
        return (
          <View
            key={i}
            style={{
              width: size,
              height: size,
              borderRadius: size / 2,
              marginRight: 4,
              backgroundColor: i === 0 ? heroColor : restColor,
              opacity: i === 0 ? 1 : 0.55,
            }}
          />
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 24 },
  scroll: { flex: 1 },
  scrollContent: { paddingBottom: 16 },

  progressRow: { flexDirection: 'row', alignItems: 'center', marginBottom: 20 },
  progressSeg: { height: 4, borderRadius: 2, marginRight: 6 },
  progressText: { fontSize: 13, marginLeft: 4 },

  eyebrow: { fontSize: 12, letterSpacing: 1.2, marginBottom: 10 },
  title: { fontSize: 32, lineHeight: 38 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12 },
  sectionLabel: { fontSize: 12, letterSpacing: 1, marginTop: 28, marginBottom: 14 },

  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' },
  card: {
    width: '48%',
    minHeight: 84,
    borderRadius: 16,
    borderWidth: 1,
    paddingVertical: 14,
    paddingHorizontal: 14,
    marginBottom: 12,
    justifyContent: 'center',
  },
  check: {
    position: 'absolute', top: 10, right: 10,
    width: 20, height: 20, borderRadius: 10,
    alignItems: 'center', justifyContent: 'center',
  },
  checkMark: { fontSize: 12, lineHeight: 14 },
  dots: { flexDirection: 'row', alignItems: 'center', marginBottom: 10, minHeight: 10 },
  cardTitle: { fontSize: 16, lineHeight: 20 },
  cardSubtitle: { fontSize: 13, lineHeight: 18, marginTop: 2 },

  earnerRow: { flexDirection: 'row', justifyContent: 'space-between' },
  earnerCard: {
    flex: 1,
    minHeight: 76,
    borderRadius: 16,
    borderWidth: 1,
    marginHorizontal: 4,
    alignItems: 'center',
    justifyContent: 'center',
  },
  earnerNumber: { fontSize: 26, lineHeight: 30 },
  earnerLabel: { fontSize: 13, lineHeight: 16, marginTop: 2 },
  helper: { fontSize: 14, lineHeight: 20, marginTop: 14 },

  footer: { paddingTop: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
