/**
 * Final Dish Selection — the onboarding-closing screen. Built to UI/UX "Onboarding
 * Style 1" (ui ux.pdf p.13): a 3-slot × 5-dish GRID (Breakfast · Lunch · Dinner columns,
 * 5 dishes each = 15), rendered in the app's cream/terracotta theme tokens. The whole
 * 15-card matrix fits on one screen (flex-filled, no scrolling).
 *
 * This is the cold-start CALIBRATION grid (RFC-CALIB-001, applying the frozen
 * `ghar_calibration_matrix_spec_v1`): each slot's 5 dishes come from `/v1/recommend`'s
 * `mode: 'calibration'` — 3 engine-predicted expected-positives + 2 planted-negatives
 * (safety-legal, low regional fit, meal-class-distant from the positives). Roles are
 * engine-assigned and NEVER shown to the user — the grid always looks like 15 plain
 * tappable dishes. INTERACTION: tap-to-like (binary). Every tap posts to `/v1/feedback`
 * (event_source='calibration') with the dish's cell_role — this banks v2 training data
 * (SP-F1) but changes NO v1 recommendation (v1-inert: S_pref stays pinned to 0).
 *
 * SKIPPABLE (spec §6): no tap-count gate — onboarding is never blocked here. Finish always
 * proceeds; `calibration_completed_at` is stamped either way via the onboarding submit.
 *
 * Reached via the intro/"curating" screen (final-dish-intro), not Screen 5 directly.
 *
 * DISHES: come from /v1/recommend calibration mode (one call per slot, inline profile since
 * onboarding isn't persisted until Finish). If the API is unreachable an error + retry shows
 * instead of the grid — never fake dishes standing in as if they were real recommendations.
 */
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { Image } from 'expo-image';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';
import { supabase } from '@/lib/supabase';
import { useOnboarding } from '@/onboarding/OnboardingContext';
import { toProfilePayload } from '@/onboarding/toProfile';
import { getRecommendation, submitOnboarding, sendFeedback } from '@/lib/gharApi';
import { dishImageUrl } from '@/lib/images';

type Dish = {
  id: string; name: string; imagePublicId?: string;
  heroDishId?: string;   // catalogue dish id (live data only) — needed to post feedback
  cellRole?: string;     // 'expected_positive' | 'planted_negative' — NEVER rendered
};
type Slot = { slot: string; dishes: Dish[] };

const SLOT_LABELS = ['Breakfast', 'Lunch', 'Dinner'] as const;

const ROWS = 5; // 5 dishes per slot

export default function FinalDishSelection() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers } = useOnboarding();
  // Multi-like set (tap-to-like, binary). Skippable — no minimum required (spec §6).
  const [liked, setLiked] = useState<string[]>([]);
  // Real dishes from the engine; empty until the first successful load (never seeded with
  // fake dishes — a genuine failure shows an error + retry instead).
  const [slots, setSlots] = useState<Slot[]>([]);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [retryToken, setRetryToken] = useState(0);
  // Signed-in user id — needed to attribute /v1/feedback taps (FeedbackRequest.user_id is required).
  const [uid, setUid] = useState<string | null>(null);
  const [finishing, setFinishing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const { data } = await supabase.auth.getSession();
      if (!cancelled) setUid(data.session?.user?.id ?? null);
    })();
    return () => { cancelled = true; };
  }, []);

  // Load real per-slot dishes: one /v1/recommend CALIBRATION-mode call per slot, inline profile
  // (the onboarding answers aren't persisted until Finish). Only swap in the live grid if EVERY
  // slot returns dishes — otherwise show an error + retry rather than fake dishes.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const date = new Date().toISOString().slice(0, 10);
      const profile = toProfilePayload(answers);
      const results = await Promise.all(
        SLOT_LABELS.map((s) => getRecommendation(null, { slot: s.toLowerCase(), date }, ROWS, profile, 'calibration')),
      );
      if (cancelled) return;
      if (!results.every((r) => r.ok && r.data.plates.length > 0)) { setStatus('error'); return; }
      setSlots(
        SLOT_LABELS.map((label, i) => {
          const r = results[i];
          // Each cell is one likeable dish; cell_role rides along (never rendered) so a tap
          // can be posted to /v1/feedback with it. Cell-unique id (slot+row) — the same dish
          // can recur across slots.
          const dishes = (r.ok ? r.data.plates : []).slice(0, ROWS).map((p, row) => ({
            id: `${label}-${row}-${p.hero_dish_ids[0] ?? p.heroes[0]}`,
            name: p.heroes[0],
            imagePublicId: p.image_public_id ?? undefined,
            heroDishId: p.hero_dish_ids[0] ?? undefined,
            cellRole: p.cell_role ?? undefined,
          }));
          return { slot: label, dishes };
        }),
      );
      setStatus('ready');
    })();
    return () => { cancelled = true; };
  }, [answers, retryToken]);

  // Tap-to-like: toggle locally, and (best-effort, live data only) post the tap as a
  // calibration signal — event_source='calibration', payload carries cell_role (never shown to
  // the user) per spec §4/§5. `tapped` reflects the NEW state (true=liked, false=un-liked).
  function toggle(slot: string, dish: Dish) {
    const willLike = !liked.includes(dish.id);
    setLiked((cur) => (cur.includes(dish.id) ? cur.filter((x) => x !== dish.id) : [...cur, dish.id]));
    if (uid && dish.heroDishId) {
      void sendFeedback({
        user_id: uid,
        event_source: 'calibration',
        dish_id: dish.heroDishId,
        slot: slot.toLowerCase(),
        payload: { cell_role: dish.cellRole, slot: slot.toLowerCase(), tapped: willLike, timestamp: new Date().toISOString() },
      }).then((res) => { if (!res.ok) console.warn('[feedback:calibration]', res.error.code); });
    }
  }

  async function finish() {
    // Submit the onboarding profile (screens 1–5) and WAIT for it to land before navigating --
    // Plan's first load asks /v1/recommend for this same profile immediately on mount, and
    // firing this in the background used to let that request win the race against the still-
    // in-flight save, 404ing with "no stored profile" even though the save succeeded moments
    // later. calibration_completed=true stamps calibration_completed_at either way (finish OR
    // skip are both "completed" — an engagement marker, not a tap-count gate, spec §6).
    setFinishing(true);
    const res = await submitOnboarding(uid, toProfilePayload(answers), true);
    if (!res.ok) console.warn('[onboarding] submit failed:', res.error.code, res.error.message);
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
          Tap every dish you'd enjoy — or skip straight to your plan.
        </Text>
      </Animated.View>

      {/* Slot headers, aligned to the 3 columns — static labels, independent of load state. */}
      <View style={styles.headerRow}>
        {SLOT_LABELS.map((label) => (
          <View key={label} style={[styles.slotPill, { backgroundColor: t.colors.heading }]}>
            <Text style={[styles.slotPillText, { color: t.colors.background, fontFamily: t.fonts.bodySemiBold }]}>
              {label}
            </Text>
          </View>
        ))}
      </View>

      {status === 'loading' && (
        <View style={styles.stateBox}>
          <Text style={[styles.stateText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Curating your dishes…
          </Text>
        </View>
      )}

      {status === 'error' && (
        <View style={styles.stateBox}>
          <Text style={[styles.stateText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Couldn't load your dishes — check your connection and try again.
          </Text>
          <Pressable
            onPress={() => setRetryToken((n) => n + 1)}
            style={({ pressed }) => [styles.retryButton, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
            <Text style={[styles.retryLabel, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              Retry
            </Text>
          </Pressable>
        </View>
      )}

      {status === 'ready' && (
        /* 5 rows × 3 columns — flex-filled so all 15 fit without scrolling. */
        <View style={styles.grid}>
          {Array.from({ length: ROWS }).map((_, row) => (
            <View key={row} style={styles.gridRow}>
              {slots.map((s) => {
                const d = s.dishes[row];
                // Empty spacer keeps the 3-column alignment if a slot returned < ROWS dishes.
                if (!d) return <View key={`${s.slot}-${row}`} style={styles.cardWrap} />;
                return (
                  <DishCard key={d.id} dish={d} liked={liked.includes(d.id)} onToggle={() => toggle(s.slot, d)} />
                );
              })}
            </View>
          ))}
        </View>
      )}

      <View style={styles.footer}>
        <Text style={[styles.count, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          {liked.length > 0 ? `${liked.length} selected` : 'No problem — skip is always fine'}
        </Text>
        <Pressable
          disabled={finishing}
          onPress={finish}
          style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed || finishing ? 0.9 : 1 }]}>
          {finishing ? (
            <ActivityIndicator color={t.colors.onSelected} />
          ) : (
            <Text style={[styles.buttonLabel, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              {liked.length > 0 ? 'Finish  →' : 'Skip  →'}
            </Text>
          )}
        </Pressable>
      </View>
    </View>
  );
}

/** A tap-to-like grid card: Cloudinary dish image (muted tile until it loads / if absent) +
 *  name + a heart badge. Liked = filled heart + near-black frame (theme `selected`). */
function DishCard({ dish, liked, onToggle }: { dish: Dish; liked: boolean; onToggle: () => void }) {
  const t = useTheme();
  const uri = dishImageUrl(dish.imagePublicId, { width: 220, height: 220 });
  return (
    <Pressable onPress={onToggle} style={({ pressed }) => [styles.cardWrap, { opacity: pressed ? 0.9 : 1 }]}>
      <View
        style={[styles.card, {
          backgroundColor: t.colors.surface,
          borderColor: liked ? t.colors.selected : 'transparent',
          borderWidth: liked ? 2 : 0,
        }]}>
        <View style={[styles.image, { backgroundColor: t.colors.surfaceMuted, overflow: 'hidden' }]}>
          {uri ? <Image source={{ uri }} style={StyleSheet.absoluteFill} contentFit="cover" transition={200} /> : null}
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
  stateBox: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 16 },
  stateText: { fontSize: 14, lineHeight: 20, textAlign: 'center', paddingHorizontal: 24 },
  retryButton: { height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 28 },
  retryLabel: { fontSize: 14 },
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
