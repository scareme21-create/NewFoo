/**
 * Root layout — one linear Stack for the whole app flow.
 *
 * WHY a Stack (not the scaffold's tabs): the flow is linear
 * (splash → auth → onboarding → dish selection) before the user ever
 * reaches the tabbed Plan area. The tab bar returns later as a nested
 * (tabs) route group; app-tabs.tsx is kept for that.
 *
 * Also loads the brand fonts (Fraunces + Mukta) and holds the native splash
 * until they're ready (no flash to a system font), and wraps everything in the
 * Ghar ThemeProvider so every screen reads tokens via useTheme().
 */
import { Stack, ThemeProvider as NavThemeProvider, DefaultTheme as NavDefaultTheme } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import { useEffect } from 'react';
import { View, Text } from 'react-native';
import { Fraunces_600SemiBold, Fraunces_700Bold } from '@expo-google-fonts/fraunces';
import { Mukta_400Regular, Mukta_500Medium, Mukta_600SemiBold } from '@expo-google-fonts/mukta';

import { ThemeProvider, useTheme } from '@/theme';
import { initErrorReporting, ErrorBoundary } from '@/lib/errorReporting';

// Hold the native splash until fonts are loaded.
SplashScreen.preventAutoHideAsync().catch(() => {});
// Crash reporting: no-op until SENTRY_DSN is set (src/config.ts). Init before anything renders
// so it can catch errors from the very first frame, including inside ThemeProvider itself —
// hence the boundary below wraps ThemeProvider, not the reverse.
initErrorReporting();

// Plain fallback (no theme tokens — ThemeProvider may be what crashed).
function CrashFallback() {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, backgroundColor: '#fff' }}>
      <Text style={{ fontSize: 16, textAlign: 'center' }}>Something went wrong. Please restart the app.</Text>
    </View>
  );
}

export default function RootLayout() {
  const [loaded, error] = useFonts({
    Fraunces_600SemiBold,
    Fraunces_700Bold,
    Mukta_400Regular,
    Mukta_500Medium,
    Mukta_600SemiBold,
  });

  useEffect(() => {
    if (loaded || error) {
      SplashScreen.hideAsync().catch(() => {});
    }
  }, [loaded, error]);

  // Stay on the native splash until fonts resolve, so the first real frame
  // already has Fraunces/Mukta rather than flashing a system font first.
  if (!loaded && !error) {
    return null;
  }

  return (
    <ErrorBoundary fallback={<CrashFallback />}>
      <ThemeProvider>
        <RootNavigator />
      </ThemeProvider>
    </ErrorBoundary>
  );
}

function RootNavigator() {
  const t = useTheme();

  // Cream navigation background so screen-to-screen transitions never flash white.
  const navTheme = {
    ...NavDefaultTheme,
    colors: { ...NavDefaultTheme.colors, background: t.colors.background },
  };

  return (
    <NavThemeProvider value={navTheme}>
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: t.colors.background },
        }}
      />
      <StatusBar style="dark" />
    </NavThemeProvider>
  );
}
