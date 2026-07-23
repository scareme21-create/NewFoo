/**
 * Onboarding stack layout — wraps Screens 1–5 in the OnboardingProvider so
 * answers accumulate across the whole flow and survive step-to-step navigation
 * (HANDOVER §4: one shared store, a single submit at the end).
 *
 * Headerless + cream content background to match the root Stack (no white flash
 * between steps); each onboarding screen draws its own "N of 5" progress and
 * Back control rather than using a native header.
 */
import { Stack } from 'expo-router';

import { useTheme } from '@/theme';
import { OnboardingProvider } from '@/onboarding/OnboardingContext';

export default function OnboardingLayout() {
  const t = useTheme();
  return (
    <OnboardingProvider>
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: t.colors.background },
        }}
      />
    </OnboardingProvider>
  );
}
