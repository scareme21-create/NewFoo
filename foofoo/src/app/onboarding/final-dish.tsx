/**
 * Final Dish Selection — the onboarding-closing screen. Built to UI/UX "Onboarding
 * Style 1" (ui ux.pdf p.13): a 3-slot × 5-dish GRID (Breakfast · Lunch · Dinner columns,
 * 5 dish cards each = 15 visible at once), rendered in the app's cream/terracotta theme
 * tokens (the mockup's green is just the mockup palette — theme tokens are authoritative).
 *
 * INTERACTION (Style 1, per the mockup caption "Select the dish you normally have at
 * home"): SINGLE-select per slot — the user picks their one usual dish for each meal.
 * ⚠ This differs from the frozen CSC calibration (RES-F13), which is a MULTI tap-to-like
 * over 3 planted-positives + 2 planted-negatives per slot. Which model wins is an open
 * founder decision (see the to-do: "decide interaction model"); this screen implements
 * the mockup as drawn and stays UI + local state only — nothing is sent yet.
 *
 * DEFERRED to the integration pass (needs the local API):
 *   - the REAL per-slot dishes come from an engine endpoint that doesn't exist yet; here
 *     we render a PLACEHOLDER set of 15 so the layout can be reviewed on-device now.
 *   - recording the picks (POST /v1/feedback once the interaction model is settled).
 */
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';

type Dish = { id: string; name: string; tags: string };
type Slot = { slot: string; dishes: Dish[] };

// PLACEHOLDER dishes — the real per-slot set (engine-chosen from the user's profile) is
// wired in the integration pass. Names/tags are stand-ins so the grid can be built now.
const SLOTS: Slot[] = [
  {
    slot: 'Breakfast',
    dishes: [
      { id: 'b1', name: 'Masala Dosa', tags: '#Crepe #Savoury #Vegan' },
      { id: 'b2', name: 'Poha', tags: '#Light #Savoury #Vegan' },
      { id: 'b3', name: 'Aloo Paratha', tags: '#Filling #Wheat' },
      { id: 'b4', name: 'Idli Sambar', tags: '#Steamed #South' },
      { id: 'b5', name: 'Upma', tags: '#Light #Savoury' },
    ],
  },
  {
    slot: 'Lunch',
    dishes: [
      { id: 'l1', name: 'Rajma Chawal', tags: '#Rice #Protein' },
      { id: 'l2', name: 'Chole Bhature', tags: '#Fried #Indulgent' },
      { id: 'l3', name: 'Veg Thali', tags: '#Balanced #Variety' },
      { id: 'l4', name: 'Bisi Bele Bath', tags: '#Rice #South' },
      { id: 'l5', name: 'Dal Tadka', tags: '#Light #Protein' },
    ],
  },
  {
    slot: 'Dinner',
    dishes: [
      { id: 'd1', name: 'Paneer Butter Masala', tags: '#Rich #Paneer' },
      { id: 'd2', name: 'Palak Paneer', tags: '#Greens #Paneer' },
      { id: 'd3', name: 'Veg Pulao', tags: '#Rice #Light' },
      { id: 'd4', name: 'Baingan Bharta', tags: '#Smoky #Vegan' },
      { id: 'd5', name: 'Kadhi Chawal', tags: '#Comfort #Tangy' },
    ],
  },
];

const ROWS = 5; // 5 dishes per slot

export default function FinalDishSelection() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  // One usual dish per slot (Style-1 single-select). Tapping the selected card clears it.
  const [picks, setPicks] = useState<Record<string, string | null>>({
    Breakfast: null, Lunch: null, Dinner: null,
  });

  function pick(slot: string, id: string) {
    setPicks((cur) => ({ ...cur, [slot]: cur[slot] === id ? null : id }));
  }

  const chosen = Object.values(picks).filter(Boolean).length;

  function finish() {
    // Plan page is next; inert until it's built (forward-reference pattern). The picks
    // become feedback events here once the interaction model + endpoint are settled.
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      <Pressable onPress={() => router.back()} style={styles.backRow} hitSlop={8}>
        <Text style={[styles.back, { color: t.colors.text, fontFamily: t.fonts.bodyMedium }]}>← Back</Text>
      </Pressable>

      <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            ALMOST DONE
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            What do you{'\n'}usually eat?
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Pick the dish you normally have at home for each meal. You can skip this.
          </Text>

          {/* Slot headers, aligned to the 3 columns below. */}
          <View style={styles.headerRow}>
            {SLOTS.map((s) => (
              <View key={s.slot} style={[styles.slotPill, { backgroundColor: t.colors.heading }]}>
                <Text style={[styles.slotPillText, { color: t.colors.background, fontFamily: t.fonts.bodySemiBold }]}>
                  {s.slot}
                </Text>
              </View>
            ))}
          </View>

          {/* 5 rows × 3 columns of dish cards. */}
          {Array.from({ length: ROWS }).map((_, row) => (
            <View key={row} style={styles.gridRow}>
              {SLOTS.map((s) => {
                const d = s.dishes[row];
                return (
                  <DishCard
                    key={d.id}
                    dish={d}
                    selected={picks[s.slot] === d.id}
                    onPress={() => pick(s.slot, d.id)}
                  />
                );
              })}
            </View>
          ))}
        </Animated.View>
      </ScrollView>

      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Text style={[styles.count, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          {chosen} of 3 chosen
        </Text>
        <Pressable
          onPress={finish}
          style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
          <Text style={[styles.buttonLabel, { fontFamily: t.fonts.bodySemiBold, color: t.colors.onSelected }]}>
            Finish  →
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

/** A grid dish card: placeholder image tile + name + tags. Selected = near-black frame
 *  (theme `selected`), matching the mockup's outlined pick. Images arrive with Cloudinary. */
function DishCard({ dish, selected, onPress }: { dish: Dish; selected: boolean; onPress: () => void }) {
  const t = useTheme();
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.cardWrap, { opacity: pressed ? 0.92 : 1 }]}>
      <View
        style={[styles.card, {
          backgroundColor: t.colors.surface,
          borderColor: selected ? t.colors.selected : 'transparent',
          borderWidth: selected ? 2 : 0,
        }]}>
        <View style={[styles.image, { backgroundColor: t.colors.surfaceMuted, borderColor: t.colors.border }]} />
        <Text numberOfLines={2} style={[styles.name, { color: t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
          {dish.name}
        </Text>
        <Text numberOfLines={1} style={[styles.tags, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          {dish.tags}
        </Text>
      </View>
    </Pressable>
  );
}

const GAP = 8;

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 20 },
  backRow: { marginBottom: 8, paddingVertical: 2, alignSelf: 'flex-start' },
  back: { fontSize: 15 },
  scroll: { flex: 1 },
  scrollContent: { paddingBottom: 16 },

  eyebrow: { fontSize: 12, letterSpacing: 1.2, marginBottom: 10 },
  title: { fontSize: 30, lineHeight: 36 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12, marginBottom: 20 },

  headerRow: { flexDirection: 'row', gap: GAP, marginBottom: GAP },
  slotPill: { flex: 1, height: 44, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  slotPillText: { fontSize: 14 },

  gridRow: { flexDirection: 'row', gap: GAP, marginBottom: GAP },
  cardWrap: { flex: 1 },
  card: { borderRadius: 14, padding: 8 },
  image: { height: 72, borderRadius: 10, borderWidth: 1, marginBottom: 8 },
  name: { fontSize: 13, lineHeight: 16 },
  tags: { fontSize: 10, lineHeight: 13, marginTop: 4 },

  footer: { paddingTop: 8 },
  count: { fontSize: 13, textAlign: 'center', marginBottom: 10 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
  skipWrap: { alignItems: 'center', marginTop: 12, paddingVertical: 6 },
  skip: { fontSize: 14 },
});
