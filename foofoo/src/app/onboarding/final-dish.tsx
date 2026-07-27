/**
 * Final Dish Selection — the onboarding-closing screen. Built to UI/UX "Onboarding
 * Style 1" (ui ux.pdf p.13): a 3-slot × 5-dish GRID (Breakfast · Lunch · Dinner columns,
 * 5 dishes each = 15), rendered in the app's cream/terracotta theme tokens. The whole
 * 15-card matrix fits on one screen (flex-filled, no scrolling).
 *
 * INTERACTION: MULTI tap-to-like — the user taps every dish they'd enjoy (♥). Rules:
 * at least one per meal (so a minimum of 3), up to all 15. NON-SKIPPABLE — Finish stays
 * disabled until each meal has at least one like. This matches the frozen CSC calibration
 * shape (multi like/dislike) far better than a single "usual dish" pick; the exact
 * planted positives/negatives + engine wiring are still the integration pass's job.
 *
 * Reached via the intro/"curating" screen (final-dish-intro), not Screen 5 directly.
 *
 * DEFERRED to the integration pass (needs the local API):
 *   - the REAL per-slot dishes (engine-chosen) replace these PLACEHOLDERS.
 *   - POSTing the likes to /v1/feedback (calibration/seed events).
 */
import { useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';
import { supabase } from '@/lib/supabase';
import { useOnboarding } from '@/onboarding/OnboardingContext';
import { toProfilePayload } from '@/onboarding/toProfile';
import { submitOnboarding } from '@/lib/gharApi';

type Dish = { id: string; name: string };
type Slot = { slot: string; dishes: Dish[] };

// PLACEHOLDER dishes — the real per-slot set (engine-chosen from the user's profile) is
// wired in the integration pass. Names are stand-ins so the grid can be built now.
const SLOTS: Slot[] = [
  {
    slot: 'Breakfast',
    dishes: [
      { id: 'b1', name: 'Masala Dosa' }, { id: 'b2', name: 'Poha' }, { id: 'b3', name: 'Aloo Paratha' },
      { id: 'b4', name: 'Idli Sambar' }, { id: 'b5', name: 'Upma' },
    ],
  },
  {
    slot: 'Lunch',
    dishes: [
      { id: 'l1', name: 'Rajma Chawal' }, { id: 'l2', name: 'Chole Bhature' }, { id: 'l3', name: 'Veg Thali' },
      { id: 'l4', name: 'Bisi Bele Bath' }, { id: 'l5', name: 'Dal Tadka' },
    ],
  },
  {
    slot: 'Dinner',
    dishes: [
      { id: 'd1', name: 'Paneer Butter Masala' }, { id: 'd2', name: 'Palak Paneer' }, { id: 'd3', name: 'Veg Pulao' },
      { id: 'd4', name: 'Baingan Bharta' }, { id: 'd5', name: 'Kadhi Chawal' },
    ],
  },
];

const ROWS = 5; // 5 dishes per slot

export default function FinalDishSelection() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers } = useOnboarding();
  // Multi-like set. At least one per slot is required to finish (min 3, max 15).
  const [liked, setLiked] = useState<string[]>([]);

  function toggle(id: string) {
    setLiked((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
  }

  // Each meal must have at least one pick before the user can finish.
  const canFinish = useMemo(
    () => SLOTS.every((s) => s.dishes.some((d) => liked.includes(d.id))),
    [liked],
  );

  async function finish() {
    if (!canFinish) return;
    // Submit the onboarding profile (screens 1–5) in the BACKGROUND, then go straight to
    // Plan — we don't block the user on the network (it may be unreachable; api.ts degrades).
    // getSession() is local (no network); the Final Dish likes become calibration feedback
    // in a later step, not part of this profile submit.
    const { data } = await supabase.auth.getSession();
    const uid = data.session?.user?.id ?? null;
    void submitOnboarding(uid, toProfilePayload(answers)).then((res) => {
      if (!res.ok) console.warn('[onboarding] submit failed:', res.error.code, res.error.message);
    });
    router.replace('/plan'); // replace() so Back doesn't re-enter onboarding
  }

  return (
    <View
      style={[
        styles.root,
        { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md, paddingBottom: insets.bottom + t.spacing.md },
      ]}>
      <Pressable onPress={() => router.back()} style={styles.backRow} hitSlop={8}>
        <Text style={[styles.back, { color: t.colors.text, fontFamily: t.fonts.bodyMedium }]}>← Back</Text>
      </Pressable>

      <Animated.View entering={FadeIn.duration(400)} style={styles.header}>
        <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          Select what you like
        </Text>
        <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          Tap every dish you'd enjoy — at least one from each meal.
        </Text>
      </Animated.View>

      {/* Slot headers, aligned to the 3 columns. */}
      <View style={styles.headerRow}>
        {SLOTS.map((s) => (
          <View key={s.slot} style={[styles.slotPill, { backgroundColor: t.colors.heading }]}>
            <Text style={[styles.slotPillText, { color: t.colors.background, fontFamily: t.fonts.bodySemiBold }]}>
              {s.slot}
            </Text>
          </View>
        ))}
      </View>

      {/* 5 rows × 3 columns — flex-filled so all 15 fit without scrolling. */}
      <View style={styles.grid}>
        {Array.from({ length: ROWS }).map((_, row) => (
          <View key={row} style={styles.gridRow}>
            {SLOTS.map((s) => {
              const d = s.dishes[row];
              return (
                <DishCard key={d.id} dish={d} liked={liked.includes(d.id)} onToggle={() => toggle(d.id)} />
              );
            })}
          </View>
        ))}
      </View>

      <View style={styles.footer}>
        <Text style={[styles.count, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          {canFinish ? `${liked.length} selected` : 'Pick at least one from each meal'}
        </Text>
        <Pressable
          onPress={finish}
          disabled={!canFinish}
          style={({ pressed }) => [
            styles.button,
            { backgroundColor: canFinish ? t.colors.selected : t.colors.disabled, opacity: pressed && canFinish ? 0.9 : 1 },
          ]}>
          <Text
            style={[styles.buttonLabel, { color: canFinish ? t.colors.onSelected : t.colors.onDisabled, fontFamily: t.fonts.bodySemiBold }]}>
            Finish  →
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

/** A tap-to-like grid card: placeholder image tile + name + a heart badge. Liked = filled
 *  heart + near-black frame (theme `selected`). Images arrive with Cloudinary. */
function DishCard({ dish, liked, onToggle }: { dish: Dish; liked: boolean; onToggle: () => void }) {
  const t = useTheme();
  return (
    <Pressable onPress={onToggle} style={({ pressed }) => [styles.cardWrap, { opacity: pressed ? 0.9 : 1 }]}>
      <View
        style={[styles.card, {
          backgroundColor: t.colors.surface,
          borderColor: liked ? t.colors.selected : 'transparent',
          borderWidth: liked ? 2 : 0,
        }]}>
        <View style={[styles.image, { backgroundColor: t.colors.surfaceMuted }]}>
          <View style={[styles.heart, { backgroundColor: liked ? t.colors.check : t.colors.surface }]}>
            <Text style={{ color: liked ? t.colors.onSelected : t.colors.textSecondary, fontSize: 12, lineHeight: 16 }}>
              {liked ? '♥' : '♡'}
            </Text>
          </View>
        </View>
        <Text numberOfLines={2} style={[styles.name, { color: t.colors.text, fontFamily: t.fonts.bodyMedium }]}>
          {dish.name}
        </Text>
      </View>
    </Pressable>
  );
}

const GAP = 8;

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 20 },
  backRow: { paddingVertical: 2, alignSelf: 'flex-start' },
  back: { fontSize: 15 },

  header: { marginTop: 8, marginBottom: 16 },
  title: { fontSize: 26, lineHeight: 32 },
  subtitle: { fontSize: 14, lineHeight: 20, marginTop: 8 },

  headerRow: { flexDirection: 'row', gap: GAP, marginBottom: GAP },
  slotPill: { flex: 1, height: 40, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  slotPillText: { fontSize: 14 },

  grid: { flex: 1 },
  gridRow: { flex: 1, flexDirection: 'row', gap: GAP, marginBottom: GAP },
  cardWrap: { flex: 1 },
  card: { flex: 1, borderRadius: 12, padding: 6 },
  image: { flex: 1, borderRadius: 8, minHeight: 40 },
  heart: {
    position: 'absolute', top: 5, right: 5, width: 24, height: 24, borderRadius: 12,
    alignItems: 'center', justifyContent: 'center',
  },
  name: { fontSize: 11, lineHeight: 14, marginTop: 5 },

  footer: { paddingTop: 10 },
  count: { fontSize: 13, textAlign: 'center', marginBottom: 10 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
