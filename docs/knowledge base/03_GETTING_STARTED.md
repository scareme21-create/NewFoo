# 03 — Getting Started

Running Ghar locally. Environment constraint: the Mac uses a **non-admin account** —
no Homebrew / global installs. Use project-local npm and the Python venv only.

## Backend API
```bash
cd ~/Desktop/Ghar/Code
./start.sh            # activates .venv, runs uvicorn on port 8080
```
Never run a raw `uvicorn` command — always `./start.sh`. Config/secrets live in
`ghar_settings.txt` (visible filename by design; the founder can't see dotfiles).

## Frontend app
```bash
cd ~/Desktop/Ghar/Code/foofoo
npx expo start        # then press a=Android, i=iOS, or scan the QR in Expo Go
```
Useful keys in the Metro terminal: **`r`** reload, and `npx expo start -c` for a
clean start (clears cache; needed when a newly-added route doesn't appear).

### App entry & the dev shortcut
Normal flow: Splash 1 → Splash 2 → Sign in/up → Create ID → Onboarding → (Plan).
While building onboarding, `foofoo/src/app/index.tsx` has a **temporary** flag
`DEV_START_AT_ONBOARDING` that boots straight into onboarding Screen 1 (skips
splash/auth so you don't sign up on every reload). Set it to `false` (or delete
the marked block) to restore the real flow. It is intentionally left uncommitted.

### API base URL (important)
`foofoo/src/config.ts` → `API_BASE_URL` points the app at the FastAPI server.
The server runs on the **Mac's LAN IP**, so on a physical device:
- **Same Wi-Fi/hotspot** as the Mac + `API_BASE_URL` = the Mac's real IP → works.
- **Expo tunnel mode** cannot reach the LAN IP → live API calls fail on-device.
- Supabase **auth** is cloud, so it works regardless.

## Tests
- Engine: `ghar_re/validate.py` (safety + regression checks) and
  `ghar_re/run_archetypes.py`.
- Frontend: `npx tsc --noEmit` (typecheck) and `npm run lint` in `foofoo/`.

## Troubleshooting
Common device/dev-server issues (grey screen, route not showing, login dropped on
reload) → see `07_TROUBLESHOOTING`.
