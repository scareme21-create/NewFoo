/**
 * Create ID — capture the user's display name (after sign-up, before onboarding).
 *
 * UI only for now: Continue is inert. Next step wires it — pre-fill from the
 * account's auth metadata when present (Google/Apple hand over a name;
 * email/password won't, so the field starts empty and the user types it), save
 * via supabase.auth.updateUser, then route into onboarding Screen 1.
 *
 * Not reachable yet (sign-up still lands on /authed); routing wired next step.
 */
import { useState } from 'react';
import {
  KeyboardAvoidingView, Platform, Pressable, StyleSheet, Text, TextInput, View,
} from 'react-native';
import Animated, { FadeIn, FadeInDown } from 'react-native-reanimated';

import { useTheme } from '@/theme';

export default function CreateId() {
  const t = useTheme();
  const [name, setName] = useState('');
  const canContinue = name.trim().length > 0;

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: t.colors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Animated.View entering={FadeIn.duration(500)} style={styles.content}>
        <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          What should we{'\n'}call you?
        </Text>
        <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
          This is the name Foo&apos; Foo&apos; will greet you with.
        </Text>

        <Text style={[styles.label, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>YOUR NAME</Text>
        <TextInput
          value={name}
          onChangeText={setName}
          placeholder="e.g. Pratikshit"
          placeholderTextColor={t.colors.textSecondary}
          autoCapitalize="words"
          autoCorrect={false}
          returnKeyType="done"
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        <Animated.View entering={FadeInDown.delay(200).duration(500)} style={styles.actions}>
          <Pressable
            disabled={!canContinue}
            onPress={() => { /* TODO(next step): save name + go to onboarding */ }}
            style={[styles.button, { backgroundColor: canContinue ? t.colors.selected : t.colors.disabled }]}>
            <Text style={[styles.buttonLabel, {
              fontFamily: t.fonts.bodySemiBold,
              color: canContinue ? t.colors.onSelected : t.colors.onDisabled,
            }]}>
              Continue  →
            </Text>
          </Pressable>
        </Animated.View>
      </Animated.View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', paddingHorizontal: 28 },
  content: { alignSelf: 'stretch' },
  title: { fontSize: 32, lineHeight: 38 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12, marginBottom: 28 },
  label: { fontSize: 12, letterSpacing: 1, marginBottom: 8 },
  input: { height: 52, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16, fontSize: 16 },
  actions: { marginTop: 28 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
