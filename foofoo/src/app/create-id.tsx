/**
 * Create ID — capture the user's display name (after sign-up, before onboarding).
 *
 * Pre-fills from the account's auth metadata when present (Google/Apple hand over
 * a name; email/password won't, so the field starts empty and the user types it).
 * Saves the name to the account via supabase.auth.updateUser, then continues
 * into the onboarding flow (Screen 1). Display name lives on the account, not the
 * onboarding profile (HANDOVER §6), so nothing here feeds the /v1/onboarding payload
 * -- it's denormalized into app_user.display_name separately (best-effort; the
 * account-side save above is the source of truth) so app-side queries never need
 * an Auth Admin API call just to show a user's name.
 */
import { useEffect, useState } from 'react';
import {
  ActivityIndicator, Keyboard, KeyboardAvoidingView, Platform, Pressable,
  StyleSheet, Text, TextInput, View,
} from 'react-native';
import Animated, { FadeIn, FadeInDown } from 'react-native-reanimated';
import { router } from 'expo-router';

import { supabase } from '@/lib/supabase';
import { useTheme } from '@/theme';
import { setDisplayName } from '@/lib/gharApi';

export default function CreateId() {
  const t = useTheme();
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Pre-fill from the account: social logins put a name in user_metadata;
  // email/password won't, so this leaves the field empty for the user to type.
  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      const m = data.user?.user_metadata ?? {};
      const guess = m.display_name || m.full_name || m.name;
      if (guess) setName(String(guess));
    });
  }, []);

  const canContinue = name.trim().length > 0 && !loading;

  async function handleContinue() {
    setLoading(true); setErrorMsg(null);
    try {
      const trimmed = name.trim();
      const { data, error } = await supabase.auth.updateUser({
        data: { display_name: trimmed },
      });
      if (error) { setErrorMsg(error.message); return; }
      // Best-effort denormalization into app_user.display_name — the account-side save
      // above is the source of truth, so a failure here never blocks onboarding.
      const uid = data.user?.id;
      if (uid) {
        void setDisplayName(uid, trimmed).then((res) => {
          if (!res.ok) console.warn('[create-id] display name sync failed:', res.error.code, res.error.message);
        });
      }
      router.replace('/onboarding/step-1'); // into the onboarding flow
    } catch (e: any) {
      setErrorMsg(e?.message ?? 'Could not save your name. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: t.colors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {/* On web, clicks on the TextInput inside bubble up to this onPress and immediately
          blur it back out (Keyboard.dismiss() blurs the focused field) -- only wire the
          dismiss-on-tap-outside behavior up on native, where it doesn't have that problem. */}
      <Pressable style={styles.flex} onPress={Platform.OS === 'web' ? undefined : () => Keyboard.dismiss()} accessible={false}>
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
          editable={!loading}
          style={[styles.input, { backgroundColor: t.colors.surface, borderColor: t.colors.border, color: t.colors.text, fontFamily: t.fonts.body }]}
        />

        {errorMsg ? <Text style={[styles.msg, { color: t.colors.primary, fontFamily: t.fonts.bodyMedium }]}>{errorMsg}</Text> : null}

        <Animated.View entering={FadeInDown.delay(200).duration(500)} style={styles.actions}>
          <Pressable
            disabled={!canContinue}
            onPress={handleContinue}
            style={[styles.button, { backgroundColor: canContinue ? t.colors.selected : t.colors.disabled }]}>
            {loading ? (
              <ActivityIndicator color={t.colors.onSelected} />
            ) : (
              <Text style={[styles.buttonLabel, {
                fontFamily: t.fonts.bodySemiBold,
                color: canContinue ? t.colors.onSelected : t.colors.onDisabled,
              }]}>
                Continue  →
              </Text>
            )}
          </Pressable>
        </Animated.View>
      </Animated.View>
      </Pressable>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', paddingHorizontal: 28 },
  flex: { flex: 1, justifyContent: 'center' }, // dismiss-on-tap layer; keeps content centred
  content: { alignSelf: 'stretch' },
  title: { fontSize: 32, lineHeight: 38 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12, marginBottom: 28 },
  label: { fontSize: 12, letterSpacing: 1, marginBottom: 8 },
  input: { height: 52, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16, fontSize: 16 },
  msg: { fontSize: 14, marginTop: 12 },
  actions: { marginTop: 28 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },
});
