# 02 — Tech Stack

Versions are the source of truth in `foofoo/package.json` and the Python venv;
this page explains *what* and *why*, not exhaustive version pins.

## Frontend (`foofoo/`)
- **Expo ~56 + React Native 0.85 + React 19** — cross-platform iOS/Android from
  one TypeScript codebase; Expo gives managed builds (EAS) without native tooling
  on the founder's non-admin Mac.
- **expo-router ~56** — file-based routing; screens are files under `src/app/`.
  The app is one linear Stack (splash → auth → onboarding → …) before the tabbed
  Plan area returns later.
- **TypeScript ~6** — typed screens/props; typed routes catch bad `router.push`
  targets at compile time.
- **react-native-reanimated 4** — entrance animations (`FadeIn`/`FadeInDown`).
- **react-native-safe-area-context ~5** — notch/inset-safe layout (`useSafeAreaInsets`).
  Works under expo-router because react-navigation provides the context.
- **@supabase/supabase-js ^2** — email/password auth (cloud; works regardless of
  local API reachability). Session is currently **in-memory** (`persistSession:false`)
  — a reload drops the login; AsyncStorage persistence is deferred to a rebuild.
- **@expo-google-fonts/fraunces + mukta** — brand fonts: Fraunces (serif headlines),
  Mukta (body). Loaded in the root layout before the first frame.
- **Theme** — a token registry + `useTheme()` hook (`src/theme/index.tsx`); screens
  never hardcode colour/spacing/type, so 2–3 switchable themes stay cheap.

## API (`ghar_api/`)
- **FastAPI + uvicorn** on **port 8080**, started only via `./start.sh` (activates
  `.venv`). Never run raw uvicorn. Endpoints call the frozen engine.

## Recommendation engine (`ghar_re/`)
- Pure Python, **frozen** and **deterministic**. Reads config YAMLs + catalogue;
  derives θ, filters (safety-first, fail-closed on allergens), scores, assembles.

## Data & ops
- **Supabase / Postgres** — profiles, reference tables (states, allergens, dishes).
  Migrations are immutable (`001–031` frozen; feature migrations `100+`).
- **Config (`config/*.yaml`)** — all weights/thresholds/rules; never hardcoded in
  code. Loaded → validated → frozen in memory.
- **Cloudinary** (images) and **EAS** (builds) per project setup.
