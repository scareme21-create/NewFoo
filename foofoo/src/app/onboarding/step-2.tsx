/**
 * Onboarding Screen 2 — "Where are you based?" (HANDOVER §5, mockup 2-a/2-b).
 *
 * Collects into OnboardingContext:
 *   - homeState (REQUIRED): searchable single-select over Indian states + UTs.
 *     Stored as the engine's canonical spelling (indianStates.ts) so
 *     zone_of_state resolves the cuisine zone.
 *   - location (OPTIONAL / skippable): "Share my location" reverse-geocodes the
 *     device GPS fix to a city + region via expo-location. If skipped or it
 *     fails, the backend falls back to home state for tier/region
 *     (RFC-ONBOARD-001 §3 GAP5) — a soft signal that degrades, never blocks.
 *     `cityTier` is left unset here: no city->tier classification list exists
 *     yet anywhere in the frozen spec/config, so the backend's existing
 *     default (`tier2`, ghar_re/profile.py) applies until one is supplied.
 */
import { useMemo, useState } from 'react';
import {
  FlatList, Modal, Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { router } from 'expo-router';
import * as Location from 'expo-location';

import { useTheme } from '@/theme';
import { useOnboarding } from '@/onboarding/OnboardingContext';
import { StepHeader } from '@/onboarding/OnboardingHeader';
import { INDIAN_STATES } from '@/onboarding/indianStates';

export default function OnboardingStep2() {
  const t = useTheme();
  const insets = useSafeAreaInsets();
  const { answers, setAnswers } = useOnboarding();

  const [pickerOpen, setPickerOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [locStatus, setLocStatus] = useState<'idle' | 'loading' | 'done' | 'error'>('idle');
  const [locMessage, setLocMessage] = useState<string | null>(null);

  const homeState = answers.homeState;
  const canContinue = homeState !== null;

  async function handleShareLocation() {
    setLocStatus('loading');
    setLocMessage(null);
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== 'granted') {
        setLocStatus('error');
        setLocMessage('Permission denied — using your home state instead.');
        return;
      }
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      const [address] = await Location.reverseGeocodeAsync({
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
      });
      const city = address?.city ?? address?.subregion ?? address?.district ?? undefined;
      const state = address?.region ?? undefined;
      if (!city && !state) {
        setLocStatus('error');
        setLocMessage("Couldn't determine your city — using your home state instead.");
        return;
      }
      setAnswers({ location: { state, city, cityTier: undefined } });
      setLocStatus('done');
      setLocMessage(city ? `Location shared — ${city}` : 'Location shared');
    } catch {
      setLocStatus('error');
      setLocMessage("Couldn't get your location — using your home state instead.");
    }
  }

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return INDIAN_STATES;
    return INDIAN_STATES.filter((s) => s.toLowerCase().includes(q));
  }, [query]);

  function selectState(state: string) {
    setAnswers({ homeState: state });
    setPickerOpen(false);
    setQuery('');
  }

  function handleContinue() {
    if (!canContinue) return;
    router.push('/onboarding/step-3');
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background, paddingTop: insets.top + t.spacing.md }]}>
      <StepHeader current={2} total={5} />

      <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <Animated.View entering={FadeIn.duration(400)}>
          <Text style={[styles.eyebrow, { color: t.colors.primary, fontFamily: t.fonts.bodySemiBold }]}>
            STEP 2 — LOCATION
          </Text>
          <Text style={[styles.title, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
            Where are{'\n'}you based?
          </Text>
          <Text style={[styles.subtitle, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Your home state shapes cuisine identity. Your location helps surface locally available ingredients.
          </Text>

          {/* --- Home state (required) --- */}
          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            HOME STATE
          </Text>
          <Text style={[styles.helper, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Determines your regional cuisine affinity — independent of where you currently live.
          </Text>
          <Pressable
            onPress={() => setPickerOpen(true)}
            style={({ pressed }) => [
              styles.field,
              { backgroundColor: t.colors.surface, borderColor: t.colors.border, opacity: pressed ? 0.95 : 1 },
            ]}>
            <Text
              style={[styles.fieldText, {
                color: homeState ? t.colors.text : t.colors.textSecondary,
                fontFamily: t.fonts.body,
              }]}>
              {homeState ?? 'Select your home state'}
            </Text>
            <Text style={[styles.chevron, { color: t.colors.textSecondary }]}>⌄</Text>
          </Pressable>

          {/* --- Current location (optional, deferred) --- */}
          <Text style={[styles.sectionLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
            CURRENT LOCATION
          </Text>
          <View style={[styles.infoBox, { backgroundColor: t.colors.surfaceMuted }]}>
            <Text style={[styles.infoText, { color: t.colors.text, fontFamily: t.fonts.body }]}>
              <Text style={{ fontFamily: t.fonts.bodySemiBold }}>State</Text> — shapes your food identity.{'\n'}
              <Text style={{ fontFamily: t.fonts.bodySemiBold }}>Location</Text> — influences locally available ingredients.
            </Text>
          </View>
          <View style={[styles.locCard, { backgroundColor: t.colors.surface, borderColor: t.colors.border }]}>
            <Text style={[styles.locTitle, { color: t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
              Allow location access
            </Text>
            <Text style={[styles.locSub, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
              Optional — makes your plan significantly more relevant.
            </Text>
            <Pressable
              disabled={locStatus === 'loading'}
              onPress={handleShareLocation}
              style={({ pressed }) => [styles.locPill, { backgroundColor: t.colors.selected, opacity: pressed || locStatus === 'loading' ? 0.9 : 1 }]}>
              <Text style={[styles.locPillText, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
                {locStatus === 'loading' ? 'Getting location…' : locStatus === 'done' ? 'Location shared ✓' : 'Share my location'}
              </Text>
            </Pressable>
            {locMessage ? (
              <Text style={[styles.locNote, { color: locStatus === 'error' ? t.colors.textSecondary : t.colors.primary, fontFamily: t.fonts.body }]}>
                {locMessage}
              </Text>
            ) : (
              <Text style={[styles.locNote, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                You can change this anytime in Settings.
              </Text>
            )}
          </View>
        </Animated.View>
      </ScrollView>

      <View style={[styles.footer, { paddingBottom: insets.bottom + t.spacing.md }]}>
        <Pressable
          disabled={!canContinue}
          onPress={handleContinue}
          style={({ pressed }) => [
            styles.button,
            { backgroundColor: canContinue ? t.colors.selected : t.colors.disabled, opacity: pressed && canContinue ? 0.9 : 1 },
          ]}>
          <Text
            style={[styles.buttonLabel, {
              fontFamily: t.fonts.bodySemiBold,
              color: canContinue ? t.colors.onSelected : t.colors.onDisabled,
            }]}>
            Continue  →
          </Text>
        </Pressable>
      </View>

      {/* Searchable state picker */}
      <Modal visible={pickerOpen} animationType="slide" transparent onRequestClose={() => setPickerOpen(false)}>
        <View style={styles.modalBackdrop}>
          <View style={[styles.modalSheet, { backgroundColor: t.colors.background, paddingBottom: insets.bottom + t.spacing.lg }]}>
            <View style={styles.modalHandleRow}>
              <Text style={[styles.modalTitle, { color: t.colors.heading, fontFamily: t.fonts.headline }]}>
                Select your home state
              </Text>
              <Pressable onPress={() => setPickerOpen(false)} hitSlop={8}>
                <Text style={[styles.modalClose, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>Close</Text>
              </Pressable>
            </View>
            <TextInput
              value={query}
              onChangeText={setQuery}
              placeholder="Search state…"
              placeholderTextColor={t.colors.textSecondary}
              autoCorrect={false}
              style={[styles.search, { backgroundColor: t.colors.surfaceMuted, color: t.colors.text, fontFamily: t.fonts.body }]}
            />
            <FlatList
              data={filtered}
              keyExtractor={(item) => item}
              keyboardShouldPersistTaps="handled"
              style={styles.list}
              renderItem={({ item }) => {
                const selected = item === homeState;
                return (
                  <Pressable onPress={() => selectState(item)} style={({ pressed }) => [styles.row, { opacity: pressed ? 0.6 : 1 }]}>
                    <Text
                      style={[styles.rowText, {
                        color: selected ? t.colors.primary : t.colors.text,
                        fontFamily: selected ? t.fonts.bodySemiBold : t.fonts.body,
                      }]}>
                      {item}
                    </Text>
                    {selected ? <Text style={[styles.rowCheck, { color: t.colors.primary }]}>✓</Text> : null}
                  </Pressable>
                );
              }}
              ListEmptyComponent={
                <Text style={[styles.empty, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                  No states match “{query}”.
                </Text>
              }
            />
          </View>
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, paddingHorizontal: 24 },
  scroll: { flex: 1 },
  scrollContent: { paddingBottom: 16 },

  eyebrow: { fontSize: 12, letterSpacing: 1.2, marginBottom: 10 },
  title: { fontSize: 32, lineHeight: 38 },
  subtitle: { fontSize: 15, lineHeight: 22, marginTop: 12 },
  sectionLabel: { fontSize: 12, letterSpacing: 1, marginTop: 28, marginBottom: 8 },
  helper: { fontSize: 14, lineHeight: 20, marginBottom: 12 },

  field: {
    height: 54, borderRadius: 14, borderWidth: 1, paddingHorizontal: 16,
    flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between',
  },
  fieldText: { fontSize: 16 },
  chevron: { fontSize: 18, marginTop: -4 },

  infoBox: { borderRadius: 14, padding: 14 },
  infoText: { fontSize: 14, lineHeight: 22 },

  locCard: { borderRadius: 16, borderWidth: 1, padding: 16, marginTop: 14 },
  locTitle: { fontSize: 16, lineHeight: 20 },
  locSub: { fontSize: 14, lineHeight: 20, marginTop: 4 },
  locPill: { height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', marginTop: 14 },
  locPillText: { fontSize: 15 },
  locNote: { fontSize: 13, lineHeight: 18, marginTop: 10, textAlign: 'center' },

  footer: { paddingTop: 8 },
  button: { height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center' },
  buttonLabel: { fontSize: 16 },

  modalBackdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)', justifyContent: 'flex-end' },
  modalSheet: { maxHeight: '80%', borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingHorizontal: 20, paddingTop: 16 },
  modalHandleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 },
  modalTitle: { fontSize: 20, lineHeight: 24 },
  modalClose: { fontSize: 15 },
  search: { height: 48, borderRadius: 12, paddingHorizontal: 14, fontSize: 16, marginBottom: 8 },
  list: { flexGrow: 0 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 14 },
  rowText: { fontSize: 16 },
  rowCheck: { fontSize: 15 },
  empty: { fontSize: 15, textAlign: 'center', paddingVertical: 24 },
});
