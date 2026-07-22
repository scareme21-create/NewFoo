/**
 * Sign in / Create account (email + password).
 *
 * UI only for now: the submit button is intentionally inert. The next step wires
 * Supabase auth + navigation — Sign In -> Plan (later), Sign Up -> Create ID ->
 * onboarding. Kept as one screen with a mode toggle since email+password sign-in
 * and sign-up share the same two fields.
 *
 * Reached from Splash 2's "Get Started" / "I already have an account" (wired next
 * step), so it isn't visible on the phone yet by design.
 */
import { useState } from 'react';
import {
  KeyboardAvoidingView, Platform, Pressable, StyleSheet, Text, TextInput, View,
} from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useLocalSearchParams } from 'expo-router';

import { useTheme } from '@/theme';

type Mode = 'signin' | 'signup';

export default function SignIn() {
  const t = useTheme();
  const params = useLocalSearchParams<{ mode?: string }>();
  const [mode, setMode] = useState<Mode>(params.mode === 'signup' ? 'signup' : 'signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  // Password min 6 is Supabase's default floor; keeps the button honest.
  const canSubmit = email.trim().length > 0 && password.length >= 6;
  const title = mode === 'signin' ? 'Welcome back' : 'Create your account';
  const cta = mode === 'signin' ? 'Sign In' : 'Create Account';

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: t.colors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Animated.View entering={FadeIn.duration(500)} style={styles.content}>
        {/* Mode toggle */}
        <View style={[styles.toggle, { backgroundColor: t.colors.surfaceMuted, borderColor: t.colors.border }]}>
          {(['signin', 'signup'] as Mode[]).map((m) => {
            const active = mode === m;
            return (
              <Pressable
                key={m}
                onPress={() => setMode(m)}
                style={[styles.toggleItem, active && { backgroundColor: t.colors.selected }]}>
                <Text style={[styles.toggleLabel, {
                  fontFamily: t.fonts.bodySemiBold,
                  color: active ? t.colors.onSelected : t.colors.textSecondary,
                }]}>
                  {m === 'signin' ? 'Sign In' : 'Sign Up'}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
          {title}
        </Text>

        <Text style={[styles.label, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>EMAIL</Text>
        <TextInput
          value={email}
          onChangeText={setEmail}
          placeholder="you@example.com"
          placeholderTextColor={t.colors.textSecondary}
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        <Text style={[styles.label, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>PASSWORD</Text>
        <TextInput
          value={password}
          onChangeText={setPassword}
          placeholder="At least 6 characters"
          placeholderTextColor={t.colors.textSecondary}
          secureTextEntry
          autoCapitalize="none"
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        {/* Inert until the next step wires Supabase auth. */}
        <Pressable
          disabled={!canSubmit}
          onPress={() => { /* TODO(next step): Supabase auth + navigation */ }}
          style={[styles.button, { backgroundColor: canSubmit ? t.colors.selected : t.colors.disabled }]}>
          <Text style={[styles.buttonLabel, {
            fontFamily: t.fonts.bodySemiBold,
            color: canSubmit ? t.colors.onSelected : t.colors.onDisabled,
          }]}>
            {cta}  →
          </Text>
        </Pressable>
      </Animated.View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', paddingHorizontal: 28 },
  content: { alignSelf: 'stretch' },
  toggle: { flexDirection: 'row', borderRadius: 28, borderWidth: 1, padding: 4, marginBottom: 28 },
  toggleItem: { flex: 1, height: 44, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  toggleLabel: { fontSize: 14 },
  title: { fontSize: 30, lineHeight: 36, marginBottom: 24 },
  label: { fontSize: 12, letterSpacing: 1, marginBottom: 8, marginTop: 8 },
  input: { height: 52, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16, fontSize: 16, marginBottom: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', marginTop: 24 },
  buttonLabel: { fontSize: 16 },
});
