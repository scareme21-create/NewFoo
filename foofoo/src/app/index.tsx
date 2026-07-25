/**
 * Splash 1 — first screen in the flow.
 *
 * Brand moment: the Foo' Foo' mark + wordmark on the cream background, in the
 * loaded Fraunces/Mukta fonts. The logo is drawn from plain views (a calendar
 * tile with a steaming bowl) so it needs no image asset and no native rebuild;
 * swap in a designed logo later without touching this screen's layout.
 *
 * Navigation is intentionally not wired yet — it holds here until Splash 2
 * exists, then we add the auto-advance. (Build order: splash 1 -> splash 2 ->
 * auth -> onboarding -> ...)
 */
import Animated, { FadeIn, FadeInDown } from 'react-native-reanimated';
import { router, Redirect } from 'expo-router';
import { useEffect } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { useTheme } from '@/theme';

// TEMP DEV SHORTCUT — remove when rewiring the real entry flow.
// Boots straight into a screen under review (currently the Plan page) so the UI can be
// built and reviewed without signing up on every reload (in-memory Supabase session
// drops the login on reload). Set to false — or delete this + the guard below — to
// restore the normal splash → auth → Create ID → onboarding flow.
const DEV_START_AT_ONBOARDING = false;
const DEV_START_ROUTE = '/plan'; // review target when the flag is on

/** Placeholder brand mark: a calendar (planning) holding a steaming dish (food). */
function FooFooMark({ size = 120 }: { size?: number }) {
  const tile = '#C75B39';
  const mark = '#FFFFFF';
  const s = (n: number) => Math.round(size * n);
  return (
    <View style={{ width: size, height: size }}>
      {/* calendar binding rings poking above the top edge */}
      <View style={{ position: 'absolute', top: 0, left: s(0.39), width: s(0.05), height: s(0.18), borderRadius: s(0.025), backgroundColor: tile }} />
      <View style={{ position: 'absolute', top: 0, left: s(0.56), width: s(0.05), height: s(0.18), borderRadius: s(0.025), backgroundColor: tile }} />
      {/* calendar tile body */}
      <View style={{ position: 'absolute', top: s(0.07), left: 0, width: size, height: size - s(0.07), borderRadius: s(0.23), backgroundColor: tile }} />
      {/* header rule */}
      <View style={{ position: 'absolute', top: s(0.24), left: s(0.25), width: s(0.5), height: 2, borderRadius: 1, backgroundColor: 'rgba(255,255,255,0.4)' }} />
      {/* steaming bowl */}
      <View style={{ position: 'absolute', top: s(0.4), left: 0, width: size, alignItems: 'center' }}>
        <View style={{ flexDirection: 'row', marginBottom: s(0.03) }}>
          <View style={{ width: s(0.035), height: s(0.12), marginHorizontal: s(0.02), borderRadius: s(0.02), backgroundColor: mark, transform: [{ rotate: '-8deg' }] }} />
          <View style={{ width: s(0.035), height: s(0.12), marginHorizontal: s(0.02), borderRadius: s(0.02), backgroundColor: mark }} />
          <View style={{ width: s(0.035), height: s(0.12), marginHorizontal: s(0.02), borderRadius: s(0.02), backgroundColor: mark, transform: [{ rotate: '8deg' }] }} />
        </View>
        <View style={{ width: s(0.52), height: s(0.033), borderRadius: s(0.02), backgroundColor: mark }} />
        <View style={{ width: s(0.44), height: s(0.2), borderColor: mark, borderWidth: s(0.033), borderTopWidth: 0, borderBottomLeftRadius: s(0.22), borderBottomRightRadius: s(0.22), backgroundColor: 'transparent' }} />
      </View>
    </View>
  );
}

export default function SplashOne() {
  const t = useTheme();

  // Auto-advance to Splash 2 after a short beat. replace() so the back
  // button doesn't return into the splash. Timer cleared if we leave early.
  useEffect(() => {
    if (DEV_START_AT_ONBOARDING) return; // dev: skip the auto-advance while jumping to onboarding
    const timer = setTimeout(() => router.replace('/splash-2'), 2200);
    return () => clearTimeout(timer);
  }, []);

  // Dev shortcut: hand straight off to the screen under review (see the flag above).
  if (DEV_START_AT_ONBOARDING) {
    return <Redirect href={DEV_START_ROUTE} />;
  }

  return (
    <View style={[styles.container, { backgroundColor: t.colors.background }]}>
      <Animated.View entering={FadeIn.duration(700)} style={styles.center}>
        <FooFooMark size={120} />
        <Text style={[styles.wordmark, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          Foo&apos; Foo&apos;
        </Text>
        <Animated.Text
          entering={FadeInDown.delay(300).duration(700)}
          style={[styles.tagline, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          Every meal, planned for you.
        </Animated.Text>
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  center: { alignItems: 'center' },
  wordmark: { fontSize: 40, marginTop: 24, letterSpacing: 0.5 },
  tagline: { fontSize: 15, marginTop: 8 },
});
