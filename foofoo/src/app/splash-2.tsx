/**
 * Splash 2 — welcome / value screen (second beat of the intro).
 *
 * Reached automatically from Splash 1 (auto-advance wired next step). States the
 * core value — Foo' Foo' removes the daily "what's for dinner" decision — and
 * offers the entry point. "Get Started" and the sign-in link lead to the
 * Sign in / Sign up screen (built next); their handlers are intentionally inert
 * until that screen exists, so tapping does nothing for now by design.
 */
import Animated, { FadeIn, FadeInDown } from 'react-native-reanimated';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useTheme } from '@/theme';

export default function SplashTwo() {
  const t = useTheme();
  return (
    <View style={[styles.container, { backgroundColor: t.colors.background }]}>
      <Animated.View entering={FadeIn.duration(600)} style={styles.content}>
        <Text style={[styles.headline, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          Never wonder{'\n'}what&apos;s for dinner.
        </Text>
        <Text style={[styles.subtext, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          Foo&apos; Foo&apos; plans your breakfast, lunch, and dinner around your home,
          your taste, and your day — so you don&apos;t have to.
        </Text>

        <Animated.View entering={FadeInDown.delay(250).duration(600)} style={styles.actions}>
          <Pressable
            onPress={() => { /* TODO(next step): open Sign in / Sign up once it exists */ }}
            style={({ pressed }) => [
              styles.button,
              { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 },
            ]}>
            <Text style={[styles.buttonLabel, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              Get Started  →
            </Text>
          </Pressable>

          <Pressable
            onPress={() => { /* TODO(next step): open Sign in / Sign up once it exists */ }}
            style={styles.linkWrap}>
            <Text style={[styles.link, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>
              I already have an account
            </Text>
          </Pressable>
        </Animated.View>
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', paddingHorizontal: 28 },
  content: { alignItems: 'flex-start' },
  headline: { fontSize: 34, lineHeight: 40 },
  subtext: { fontSize: 15, lineHeight: 22, marginTop: 16 },
  actions: { alignSelf: 'stretch', marginTop: 40 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
  linkWrap: { alignItems: 'center', marginTop: 16, paddingVertical: 8 },
  link: { fontSize: 14 },
});
