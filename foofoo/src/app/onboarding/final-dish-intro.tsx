/**
 * Final Dish — intro / "curating" screen. Sits between Screen 5 and the Final Dish grid:
 * reassures the user that meals were curated from their inputs, then hands off to the
 * feedback grid. NON-SKIPPABLE (the calibration that follows is required), so the only
 * way forward is Continue.
 *
 * The brief "curating" pause is cosmetic for now; in the integration pass this screen is
 * the natural place to fetch the real per-slot CSC matrix before showing the grid.
 */
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router, useLocalSearchParams } from 'expo-router';

import { useTheme } from '@/theme';

export default function FinalDishIntro() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const [ready, setReady] = useState(false);
  // Which Final Dish style this intro leads into: the grid (default) or the swipe deck.
  // Lets the same "curating" pre-screen front both styles during the comparison phase.
  const { style } = useLocalSearchParams<{ style?: string }>();
  const target =
    style === 'plan' ? '/plan'
    : style === 'style2' ? '/onboarding/final-dish-style2'
    : '/onboarding/final-dish';

  useEffect(() => {
    // Cosmetic "curating" beat; becomes the real matrix fetch in the integration pass.
    const timer = setTimeout(() => setReady(true), 1400);
    return () => clearTimeout(timer);
  }, []);

  return (
    <View
      style={[
        styles.root,
        { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md, paddingBottom: insets.bottom + t.spacing.md },
      ]}>
      <Animated.View entering={FadeIn.duration(400)} style={styles.body}>
        <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
          ALMOST DONE
        </Text>
        <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          We've curated a few{'\n'}meals for you
        </Text>
        <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          Based on your answers, we've put together some dishes. Tell us which ones you'd
          enjoy — that's the last step and then you're all set.
        </Text>
      </Animated.View>

      <View style={styles.footer}>
        {ready ? (
          <Pressable
            onPress={() => router.replace(target)}
            style={({ pressed }) => [styles.button, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
            <Text style={[styles.buttonLabel, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              Show me  →
            </Text>
          </Pressable>
        ) : (
          <View style={styles.loading}>
            <ActivityIndicator color={t.colors.primary} />
            <Text style={[styles.loadingText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
              Curating your meals…
            </Text>
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 24, justifyContent: 'space-between' },
  body: { flex: 1, justifyContent: 'center' },
  eyebrow: { fontSize: 12, letterSpacing: 1.2, marginBottom: 12 },
  title: { fontSize: 34, lineHeight: 40 },
  subtitle: { fontSize: 16, lineHeight: 24, marginTop: 16 },

  footer: { minHeight: 72, justifyContent: 'center' },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
  loading: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 12 },
  loadingText: { fontSize: 15 },
});
