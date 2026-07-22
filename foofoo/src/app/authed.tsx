/**
 * Temporary post-auth landing ("You're in").
 *
 * Throwaway target to prove the auth round-trip end to end before the real
 * destinations exist. Per the Page-3 flow this is later replaced by:
 *   Sign Up -> Create ID -> onboarding      Sign In -> Plan page
 * Sign out here lets you re-test (in-memory session, so a reload also clears it).
 */
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';

import { supabase } from '@/lib/supabase';
import { useTheme } from '@/theme';

export default function Authed() {
  const t = useTheme();
  const [email, setEmail] = useState<string | null>(null);

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => setEmail(data.user?.email ?? null));
  }, []);

  async function handleSignOut() {
    await supabase.auth.signOut();
    router.replace('/sign-in?mode=signin');
  }

  return (
    <View style={[styles.container, { backgroundColor: t.colors.background }]}>
      <Text style={[styles.check, { color: t.colors.success }]}>✓</Text>
      <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
        You&apos;re in
      </Text>
      <Text style={[styles.sub, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
        {email ? `Signed in as ${email}` : 'Signed in'}
      </Text>
      <Text style={[styles.note, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
        Temporary screen — Create ID, onboarding and the Plan page come next.
      </Text>
      <Pressable onPress={handleSignOut} style={[styles.button, { borderColor: t.colors.border }]}>
        <Text style={[styles.buttonLabel, { color: t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
          Sign out
        </Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 28 },
  check: { fontSize: 56, marginBottom: 8 },
  title: { fontSize: 32, lineHeight: 38 },
  sub: { fontSize: 15, marginTop: 12, textAlign: 'center' },
  note: { fontSize: 13, marginTop: 24, textAlign: 'center', opacity: 0.8 },
  button: { height: 52, borderRadius: 26, borderWidth: 1, paddingHorizontal: 32, alignItems: 'center', justifyContent: 'center', marginTop: 40 },
  buttonLabel: { fontSize: 15 },
});
