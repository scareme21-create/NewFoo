/**
 * ⚠ STATUS: FINALIZED BUT NOT USED. Style 1 (the grid, final-dish.tsx) was chosen as the
 * Final Dish design (see PKB 06_DECISIONS D-007). This swipe-deck alternative is retained
 * for reference but is DELINKED — no route navigates here. To revive it, re-wire the intro
 * (final-dish-intro.tsx) to point at this screen. Do not delete without founder sign-off.
 *
 * Final Dish Selection — "Onboarding Style 2" (ui ux.pdf p.14): a SWIPE DECK.
 * "Swipe Left to Reject and Right to Accept" — one large, rich dish card at a time
 * (image + name + description + tags), grouped by slot (Breakfast → Lunch → Dinner).
 * Rendered in the app's cream/terracotta theme tokens (mockup green is just the mockup).
 *
 * NON-SKIPPABLE: the deck runs all 15 (5 per meal × 3), and when it's done says "I think I
 * have enough here" → Finish. Swipe Like/Dislike is the MULTI like/dislike signal the frozen
 * CSC calibration (RES-F13) wants — see the to-do "reconcile interaction model".
 *
 * IMPLEMENTATION: RN core PanResponder + Animated (no react-native-gesture-handler, so
 * no GestureHandlerRootView needed at the app root — keeps this screen self-contained).
 * The header ← / → arrows are tap fallbacks for reject / accept.
 *
 * DEFERRED to the integration pass: real per-slot dishes from the engine (placeholders
 * here) and POSTing the accept/reject decisions to /v1/feedback. UI + local state only.
 */
import { useEffect, useRef, useState } from 'react';
import { Animated, Dimensions, PanResponder, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { useTheme } from '@/theme';

type Card = { id: string; slot: string; name: string; desc: string; tags: string };

const DESC = 'A popular and iconic dish — a placeholder description until real dish copy is wired in the integration pass.';

// PLACEHOLDER deck — the real per-slot dishes come from the engine later. Flattened across
// slots so the deck runs Breakfast → Lunch → Dinner.
const DECK: Card[] = [
  { id: 'b1', slot: 'Breakfast', name: 'Masala Dosa', desc: DESC, tags: '#South Indian #Crepe #Savoury #Vegan' },
  { id: 'b2', slot: 'Breakfast', name: 'Poha', desc: DESC, tags: '#Light #Savoury #Vegan' },
  { id: 'b3', slot: 'Breakfast', name: 'Aloo Paratha', desc: DESC, tags: '#Filling #Wheat #Comfort' },
  { id: 'b4', slot: 'Breakfast', name: 'Idli Sambar', desc: DESC, tags: '#Steamed #South Indian' },
  { id: 'b5', slot: 'Breakfast', name: 'Upma', desc: DESC, tags: '#Light #Savoury #Vegan' },
  { id: 'l1', slot: 'Lunch', name: 'Rajma Chawal', desc: DESC, tags: '#Rice #Protein #Comfort' },
  { id: 'l2', slot: 'Lunch', name: 'Chole Bhature', desc: DESC, tags: '#Fried #Indulgent' },
  { id: 'l3', slot: 'Lunch', name: 'Veg Thali', desc: DESC, tags: '#Balanced #Variety' },
  { id: 'l4', slot: 'Lunch', name: 'Bisi Bele Bath', desc: DESC, tags: '#Rice #South Indian' },
  { id: 'l5', slot: 'Lunch', name: 'Dal Tadka', desc: DESC, tags: '#Light #Protein #Vegan' },
  { id: 'd1', slot: 'Dinner', name: 'Paneer Butter Masala', desc: DESC, tags: '#Rich #Paneer' },
  { id: 'd2', slot: 'Dinner', name: 'Palak Paneer', desc: DESC, tags: '#Greens #Paneer' },
  { id: 'd3', slot: 'Dinner', name: 'Veg Pulao', desc: DESC, tags: '#Rice #Light #Vegan' },
  { id: 'd4', slot: 'Dinner', name: 'Baingan Bharta', desc: DESC, tags: '#Smoky #Vegan' },
  { id: 'd5', slot: 'Dinner', name: 'Kadhi Chawal', desc: DESC, tags: '#Comfort #Tangy' },
];

const SCREEN_W = Dimensions.get('window').width;
const SWIPE_THRESHOLD = SCREEN_W * 0.25;

export default function FinalDishSwipeDeck() {
  const t = useTheme();
  const insets = useSafeAreaInsets();

  const [index, setIndex] = useState(0);
  const indexRef = useRef(0); // kept in sync so the (stable) PanResponder never reads a stale index
  useEffect(() => { indexRef.current = index; }, [index]);

  // decisions[id] = 'accept' | 'reject' — local only until /v1/feedback is wired.
  const decisions = useRef<Record<string, 'accept' | 'reject'>>({}).current;
  const position = useRef(new Animated.ValueXY()).current;

  function onSwipeComplete(dir: 'accept' | 'reject') {
    const card = DECK[indexRef.current];
    if (card) decisions[card.id] = dir;
    position.setValue({ x: 0, y: 0 });
    setIndex((i) => i + 1);
  }

  function forceSwipe(dir: 'accept' | 'reject') {
    Animated.timing(position, {
      toValue: { x: dir === 'accept' ? SCREEN_W * 1.5 : -SCREEN_W * 1.5, y: 0 },
      duration: 220,
      useNativeDriver: false,
    }).start(() => onSwipeComplete(dir));
  }

  const panResponder = useRef(
    PanResponder.create({
      onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 6,
      onPanResponderMove: (_, g) => position.setValue({ x: g.dx, y: g.dy }),
      onPanResponderRelease: (_, g) => {
        if (g.dx > SWIPE_THRESHOLD) forceSwipe('accept');
        else if (g.dx < -SWIPE_THRESHOLD) forceSwipe('reject');
        else Animated.spring(position, { toValue: { x: 0, y: 0 }, useNativeDriver: false }).start();
      },
    }),
  ).current;

  const rotate = position.x.interpolate({
    inputRange: [-SCREEN_W / 2, 0, SCREEN_W / 2],
    outputRange: ['-8deg', '0deg', '8deg'],
  });
  const acceptOpacity = position.x.interpolate({ inputRange: [0, SWIPE_THRESHOLD], outputRange: [0, 1], extrapolate: 'clamp' });
  const rejectOpacity = position.x.interpolate({ inputRange: [-SWIPE_THRESHOLD, 0], outputRange: [1, 0], extrapolate: 'clamp' });

  const card = DECK[index];
  const done = index >= DECK.length;

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      {/* Header: back · instruction · reject/accept arrows */}
      <View style={styles.header}>
        <Pressable onPress={() => router.back()} hitSlop={8}>
          <Text style={[styles.arrow, { color: t.colors.text }]}>←</Text>
        </Pressable>
        <View style={[styles.instructionPill, { backgroundColor: t.colors.heading }]}>
          <Text style={[styles.instructionText, { color: t.colors.background, fontFamily: t.fonts.bodySemiBold }]}>
            Swipe left to reject, right to accept
          </Text>
        </View>
        <Pressable onPress={() => !done && forceSwipe('accept')} hitSlop={8}>
          <Text style={[styles.arrow, { color: done ? t.colors.textSecondary : t.colors.primary }]}>→</Text>
        </Pressable>
      </View>

      <View style={styles.stage}>
        {done ? (
          <View style={styles.doneWrap}>
            <Text style={[styles.doneTitle, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
              I think I have{'\n'}enough here
            </Text>
            <Text style={[styles.doneSub, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
              Thanks — that's plenty to start learning your taste.{'\n'}
              {Object.values(decisions).filter((d) => d === 'accept').length} liked ·{' '}
              {Object.values(decisions).filter((d) => d === 'reject').length} passed
            </Text>
          </View>
        ) : (
          <>
            <Text style={[styles.slotLabel, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
              {card.slot.toUpperCase()} · {index + 1} of {DECK.length}
            </Text>
            <Animated.View
              {...panResponder.panHandlers}
              style={[
                styles.card,
                { backgroundColor: t.colors.surface, borderColor: t.colors.border },
                { transform: [{ translateX: position.x }, { translateY: position.y }, { rotate }] },
              ]}>
              {/* like / nope badges that fade in as you drag */}
              <Animated.View style={[styles.badge, styles.badgeAccept, { borderColor: t.colors.success, opacity: acceptOpacity }]}>
                <Text style={[styles.badgeText, { color: t.colors.success }]}>LIKE</Text>
              </Animated.View>
              <Animated.View style={[styles.badge, styles.badgeReject, { borderColor: t.colors.primary, opacity: rejectOpacity }]}>
                <Text style={[styles.badgeText, { color: t.colors.primary }]}>DISLIKE</Text>
              </Animated.View>

              <View style={[styles.image, { backgroundColor: t.colors.surfaceMuted, borderColor: t.colors.border }]} />
              <Text style={[styles.name, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>{card.name}</Text>
              <Text numberOfLines={3} style={[styles.desc, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                {card.desc}
              </Text>
              <Text numberOfLines={1} style={[styles.tags, { color: t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
                {card.tags}
              </Text>
            </Animated.View>

            {/* Tap fallbacks under the card */}
            <View style={styles.actions}>
              <Pressable
                onPress={() => forceSwipe('reject')}
                style={({ pressed }) => [styles.actionBtn, { borderColor: t.colors.border, opacity: pressed ? 0.8 : 1 }]}>
                <Text style={[styles.actionText, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>✕  Dislike</Text>
              </Pressable>
              <Pressable
                onPress={() => forceSwipe('accept')}
                style={({ pressed }) => [styles.actionBtn, { borderColor: t.colors.border, opacity: pressed ? 0.8 : 1 }]}>
                <Text style={[styles.actionText, { color: t.colors.success, fontFamily: t.fonts.bodySemiBold }]}>♥  Like</Text>
              </Pressable>
            </View>
          </>
        )}
      </View>

      {/* Non-skippable: Finish only appears once the whole deck is swiped. */}
      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        {done && (
          <Pressable
            onPress={() => router.replace({ pathname: '/onboarding/final-dish-intro', params: { style: 'plan' } })}
            style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
            <Text style={[styles.buttonLabel, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              Finish  →
            </Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 20 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 8 },
  arrow: { fontSize: 26, width: 28, textAlign: 'center' },
  instructionPill: { flex: 1, height: 48, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12 },
  instructionText: { fontSize: 14, textAlign: 'center' },

  stage: { flex: 1, justifyContent: 'center' },
  slotLabel: { fontSize: 12, letterSpacing: 1, marginBottom: 14, textAlign: 'center' },

  card: { borderRadius: 20, borderWidth: 1, padding: 18, minHeight: 380, justifyContent: 'flex-start' },
  image: { height: 200, borderRadius: 14, borderWidth: 1, marginBottom: 16 },
  name: { fontSize: 26, lineHeight: 32 },
  desc: { fontSize: 15, lineHeight: 22, marginTop: 10 },
  tags: { fontSize: 13, lineHeight: 18, marginTop: 14 },

  badge: { position: 'absolute', top: 52, borderWidth: 3, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 4, zIndex: 2 },
  badgeAccept: { right: 60, transform: [{ rotate: '12deg' }] },
  badgeReject: { left: 60, transform: [{ rotate: '-12deg' }] },
  badgeText: { fontSize: 22, fontWeight: '800', letterSpacing: 1 },

  actions: { flexDirection: 'row', gap: 12, marginTop: 20 },
  actionBtn: { flex: 1, height: 52, borderRadius: 26, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  actionText: { fontSize: 16 },

  doneWrap: { alignItems: 'center' },
  doneTitle: { fontSize: 32, lineHeight: 38 },
  doneSub: { fontSize: 15, lineHeight: 22, marginTop: 10 },

  footer: { minHeight: 68, justifyContent: 'center', paddingTop: 10 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
