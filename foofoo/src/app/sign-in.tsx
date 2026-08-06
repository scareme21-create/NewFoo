/**
 * Sign in / Create account (email + password) — live auth.
 *
 * Sign Up  -> supabase.auth.signUp
 * Sign In  -> supabase.auth.signInWithPassword
 * Shows a loading state + real error messages; on success routes to the
 * temporary /authed landing (replaced by Create ID / Plan later).
 *
 * Email confirmation: if the Supabase project has "Confirm email" ON, sign-up
 * returns no session (data.session null) and the user must confirm via email
 * before signing in — handled below with a clear notice.
 */
import { useEffect, useState } from 'react';
import {
  ActivityIndicator, Keyboard, KeyboardAvoidingView, Platform, Pressable,
  StyleSheet, Text, TextInput, View,
} from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { router, useLocalSearchParams } from 'expo-router';

import { supabase } from '@/lib/supabase';
import { useTheme } from '@/theme';

type Mode = 'signin' | 'signup';

export default function SignIn() {
  const t = useTheme();
  const params = useLocalSearchParams<{ mode?: string }>();
  // Initial state must match the statically pre-rendered HTML (always 'signin' --
  // build time has no real query string), so the ?mode=signup override is applied
  // client-side after mount instead of read directly into useState. Reading it
  // directly caused a hydration text mismatch (React error #418) on the web build.
  const [mode, setMode] = useState<Mode>('signin');

  useEffect(() => {
    if (params.mode === 'signup') setMode('signup');
  }, [params.mode]);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canSubmit = email.trim().length > 0 && password.length >= 6 && !loading;
  const title = mode === 'signin' ? 'Welcome back' : 'Create your account';
  const cta = mode === 'signin' ? 'Sign In' : 'Create Account';

  function switchMode(m: Mode) {
    setMode(m); setErrorMsg(null); setNotice(null);
  }

  async function handleSubmit() {
    setLoading(true); setErrorMsg(null); setNotice(null);
    try {
      if (mode === 'signup') {
        const { data, error } = await supabase.auth.signUp({ email: email.trim(), password });
        if (error) { setErrorMsg(error.message); return; }
        if (!data.session) {
          setNotice('Account created. Check your email to confirm, then sign in.');
          setMode('signin');
          return;
        }
        router.replace('/create-id');
      } else {
        const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
        if (error) { setErrorMsg(error.message); return; }
        router.replace('/plan'); // existing user lands on the Plan (Home) page
      }
    } catch (e: any) {
      setErrorMsg(e?.message ?? 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: t.colors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {/* On web, clicks on the TextInputs inside bubble up to this onPress and immediately
          blur them back out (Keyboard.dismiss() blurs the focused field) -- only wire the
          dismiss-on-tap-outside behavior up on native, where it doesn't have that problem. */}
      <Pressable style={styles.flex} onPress={Platform.OS === 'web' ? undefined : () => Keyboard.dismiss()} accessible={false}>
      <Animated.View entering={FadeIn.duration(500)} style={styles.content}>
        <View style={[styles.toggle, { backgroundColor: t.colors.surfaceMuted, borderColor: t.colors.border }]}>
          {(['signin', 'signup'] as Mode[]).map((m) => {
            const active = mode === m;
            return (
              <Pressable key={m} onPress={() => switchMode(m)}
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
          value={email} onChangeText={setEmail}
          placeholder="you@example.com" placeholderTextColor={t.colors.textSecondary}
          keyboardType="email-address" autoCapitalize="none" autoCorrect={false} editable={!loading}
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        <Text style={[styles.label, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>PASSWORD</Text>
        <TextInput
          value={password} onChangeText={setPassword}
          placeholder="At least 6 characters" placeholderTextColor={t.colors.textSecondary}
          secureTextEntry autoCapitalize="none" editable={!loading}
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        {errorMsg ? <Text style={[styles.msg, { color: t.colors.primary, fontFamily: t.fonts.bodyMedium }]}>{errorMsg}</Text> : null}
        {notice ? <Text style={[styles.msg, { color: t.colors.success, fontFamily: t.fonts.bodyMedium }]}>{notice}</Text> : null}

        <Pressable disabled={!canSubmit} onPress={handleSubmit}
          style={[styles.button, { backgroundColor: canSubmit ? t.colors.selected : t.colors.disabled }]}>
          {loading ? (
            <ActivityIndicator color={t.colors.onSelected} />
          ) : (
            <Text style={[styles.buttonLabel, {
              fontFamily: t.fonts.bodySemiBold,
              color: canSubmit ? t.colors.onSelected : t.colors.onDisabled,
            }]}>
              {cta}  →
            </Text>
          )}
        </Pressable>
      </Animated.View>
      </Pressable>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', paddingHorizontal: 28 },
  flex: { flex: 1, justifyContent: 'center' }, // dismiss-on-tap layer; keeps content centred
  content: { alignSelf: 'stretch' },
  toggle: { flexDirection: 'row', borderRadius: 28, borderWidth: 1, padding: 4, marginBottom: 28 },
  toggleItem: { flex: 1, height: 44, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  toggleLabel: { fontSize: 14 },
  title: { fontSize: 30, lineHeight: 36, marginBottom: 24 },
  label: { fontSize: 12, letterSpacing: 1, marginBottom: 8, marginTop: 8 },
  input: { height: 52, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16, fontSize: 16, marginBottom: 8 },
  msg: { fontSize: 14, marginTop: 8, marginBottom: 4 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', marginTop: 24 },
  buttonLabel: { fontSize: 16 },
});
