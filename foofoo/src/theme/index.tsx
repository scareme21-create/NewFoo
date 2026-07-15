/**
 * Ghar theme system — single source of truth for colours, spacing, radius, type.
 *
 * WHY a registry + hook: screens read tokens via useTheme() and never hardcode
 * values, so adding a 2nd/3rd theme later is just one more token set below, with
 * zero screen rewrites (founder wants 2–3 switchable themes).
 *
 * Kept separate from the old scaffold constants/theme.ts on purpose, so the
 * current app keeps running while the real flow is built on top.
 */
import React, { createContext, useContext, useMemo, useState } from 'react';

// --- Theme #1: Ghar (warm, homely; matches the onboarding visual) ---
const ghar = {
  name: 'ghar',
  colors: {
    background: '#FBF3E4',    // cream — app background
    surface: '#FFFFFF',       // card surface
    surfaceMuted: '#F5EDDD',  // subtle section fill
    primary: '#C75B39',       // terracotta — step labels, accents, active dots
    accent: '#E8A33D',        // haldi gold — sparing highlight
    heading: '#2A211C',       // near-black warm — big serif headlines
    text: '#2A211C',          // primary body text
    textSecondary: '#8B8177', // muted subtext
    border: '#E8DEC8',        // hairline on cream
    selected: '#1C1A18',      // committed/selected card + primary button
    onSelected: '#FFFFFF',    // text/icon on a selected surface
    check: '#C75B39',         // selected check badge
    success: '#3F7A5A',       // "profile applied" green — used sparingly
    disabled: '#E4DBC9',      // disabled button fill
    onDisabled: '#A99F8D',    // disabled button text
  },
  spacing: { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 },
  radius: { sm: 12, card: 16, pill: 28 },
  fonts: {
    headline: 'Fraunces_600SemiBold',
    headlineBold: 'Fraunces_700Bold',
    body: 'Mukta_400Regular',
    bodyMedium: 'Mukta_500Medium',
    bodySemiBold: 'Mukta_600SemiBold',
  },
  // Reusable text styles so every screen stays consistent.
  type: {
    stepLabel:    { fontFamily: 'Mukta_600SemiBold', fontSize: 12, letterSpacing: 1, lineHeight: 16 },
    title:        { fontFamily: 'Fraunces_700Bold',  fontSize: 34, lineHeight: 40 },
    subtitle:     { fontFamily: 'Mukta_400Regular',  fontSize: 15, lineHeight: 22 },
    sectionLabel: { fontFamily: 'Mukta_600SemiBold', fontSize: 12, letterSpacing: 1, lineHeight: 16 },
    cardTitle:    { fontFamily: 'Mukta_600SemiBold', fontSize: 16, lineHeight: 20 },
    cardDesc:     { fontFamily: 'Mukta_400Regular',  fontSize: 13, lineHeight: 18 },
    button:       { fontFamily: 'Mukta_600SemiBold', fontSize: 16, lineHeight: 20 },
    body:         { fontFamily: 'Mukta_400Regular',  fontSize: 15, lineHeight: 22 },
  },
} as const;

// Registry — add theme #2 / #3 here later (same shape) and they just work.
export const themes = { ghar } as const;
export type ThemeName = keyof typeof themes;
export type Theme = typeof ghar;

type ThemeContextValue = {
  theme: Theme;
  themeName: ThemeName;
  setThemeName: (name: ThemeName) => void;
};

const ThemeContext = createContext<ThemeContextValue>({
  theme: themes.ghar,
  themeName: 'ghar',
  setThemeName: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // In-memory for now; persisting the choice (AsyncStorage) comes later.
  const [themeName, setThemeName] = useState<ThemeName>('ghar');
  const value = useMemo(
    () => ({ theme: themes[themeName], themeName, setThemeName }),
    [themeName],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

// Screens use this: const t = useTheme(); t.colors.primary, t.spacing.lg, t.type.title
export function useTheme(): Theme {
  return useContext(ThemeContext).theme;
}

// For a future settings screen to switch themes.
export function useThemeControls() {
  const { themeName, setThemeName } = useContext(ThemeContext);
  return { themeName, setThemeName, available: Object.keys(themes) as ThemeName[] };
}
