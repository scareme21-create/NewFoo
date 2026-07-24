# 07 — Troubleshooting

Recurring dev/environment issues and their fixes. Neither spec nor feature docs.

## A new onboarding screen / route doesn't appear on the device
Fast Refresh often doesn't register a **newly-added** expo-router route file. The
running app is still on the old bundle, so navigating to it does nothing or shows
"Unmatched Route".
**Fix:** press `r` in Metro to reload; if it persists, stop Metro (Ctrl-C) and run
`npx expo start -c` (clears cache and re-scans the routes folder).

## I have to sign up again on every reload
The Supabase client uses an **in-memory** session (`persistSession:false` in
`lib/supabase.ts`), so a reload forgets the login. This is a known dev limitation
(AsyncStorage persistence is deferred to a rebuild).
**Workaround while building onboarding:** the `DEV_START_AT_ONBOARDING` flag in
`src/app/index.tsx` boots straight into onboarding, bypassing sign-up. Set it back
to `false` when done.

## Live API calls fail on my phone (but auth works)
The FastAPI server is on the Mac's LAN IP. Under **Expo tunnel** the phone can't
reach it.
**Fix:** put phone + Mac on the same Wi-Fi/hotspot and set `API_BASE_URL`
(`src/config.ts`) to the Mac's real IP — or deploy the backend. Supabase auth is
cloud, so it keeps working regardless.

## Continue is dark/tappable but "does nothing"
While screens are built one at a time, a screen's Continue is intentionally inert
until the next screen exists (mirrors the splash-2 pattern). Not a bug — the next
screen wires it up.

## `npx tsc` reports no config / runs against the wrong project
The shell's working directory can reset between commands. Run typechecks from
`foofoo/` explicitly: `cd ~/Desktop/Ghar/Code/foofoo && npx tsc --noEmit`.
