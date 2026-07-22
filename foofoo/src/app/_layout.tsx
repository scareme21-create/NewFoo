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
import { Fraunces_600SemiBold, Fraunces_700Bold } from '@expo-google-fonts/fraunces';
import { Mukta_400Regular, Mukta_500Medium, Mukta_600SemiBold } from '@expo-google-fonts/mukta';

import { ThemeProvider, useTheme } from '@/theme';

// Hold the native splash until fonts are loaded.
SplashScreen.preventAutoHideAsync().catch(() => {});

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
    <ThemeProvider>
      <RootNavigator />
    </ThemeProvider>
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
