/**
 * Supabase client (auth).
 *
 * Option A — in-memory session: the login lives in memory for the running app
 * session only, so a full dev reload (pressing r) forgets it and you replay
 * splash -> sign-in. This avoids a native storage module and the EAS rebuild it
 * would need; real keep-signed-in persistence (AsyncStorage) folds into the next
 * rebuild we do anyway.
 *
 * Keys come from .env (Expo inlines EXPO_PUBLIC_* at build time), never
 * hardcoded, so they stay out of git.
 */
import 'react-native-url-polyfill/auto';
import { createClient } from '@supabase/supabase-js';

const url = process.env.EXPO_PUBLIC_SUPABASE_URL;
const anonKey = process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY;

// Clear message instead of a cryptic null crash if .env didn't load.
if (!url || !anonKey) {
  throw new Error(
    'Supabase keys missing. Check EXPO_PUBLIC_SUPABASE_URL and ' +
    'EXPO_PUBLIC_SUPABASE_ANON_KEY in .env, then restart Expo.',
  );
}

export const supabase = createClient(url, anonKey, {
  auth: {
    persistSession: false,      // in-memory only (Option A) — no AsyncStorage/rebuild
    autoRefreshToken: true,     // refresh the token while the app is running
    detectSessionInUrl: false,  // no URL-based auth in React Native
  },
});
