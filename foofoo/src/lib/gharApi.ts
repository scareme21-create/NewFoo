/**
 * Typed calls to the Ghar meal API, over the resilient client (api.ts). Types mirror
 * ghar_api/app/models.py. Base URL comes from src/config.ts — to test from a phone on a
 * different network than the Mac, point API_BASE_URL at a tunnel (cloudflared/ngrok) or a
 * deploy; the LAN IP only works when the phone and Mac share a Wi-Fi.
 *
 * Every call returns an ApiResult (never throws): callers degrade gracefully on
 * {ok:false, error.code:'NETWORK'|'TIMEOUT'} rather than trapping the user.
 */
import { getJson, postJson, type ApiResult } from './api';

// GET /health — §12 fail-closed health probe (used to confirm reachability).
export type Health = { status: string; db_reachable?: boolean; loaded?: boolean };
export function getHealth(): Promise<ApiResult<Health>> {
  return getJson<Health>('/health');
}

// POST /v1/onboarding — stores the profile + derives θ. `profile` = toProfilePayload(answers).
export type OnboardingResponse = { app_user_id: string; stored: boolean; theta: Record<string, unknown> };
export function submitOnboarding(
  userId: string | null,
  profile: Record<string, unknown>,
  calibrationCompleted = false, // RFC-CALIB-001 §6: stamps calibration_completed_at
): Promise<ApiResult<OnboardingResponse>> {
  return postJson<OnboardingResponse>('/v1/onboarding', {
    user_id: userId, profile, calibration_completed: calibrationCompleted,
  });
}

// POST /v1/account/display-name — denormalizes the Supabase Auth display name (set at
// create-id, before the onboarding profile exists) into app_user.display_name. Account-level,
// never sent as part of /v1/onboarding's profile payload.
export type SetDisplayNameResponse = { app_user_id: string; display_name: string };
export function setDisplayName(userId: string, displayName: string): Promise<ApiResult<SetDisplayNameResponse>> {
  return postJson<SetDisplayNameResponse>('/v1/account/display-name', { user_id: userId, display_name: displayName });
}

// POST /v1/recommend — ranked plates for ONE meal slot (call once per slot for a day).
// Plate now carries the primary hero's display metadata (time/calories/difficulty/tags) plus
// its Cloudinary image public_id; each degrades to empty/null when unavailable.
export type Plate = {
  rank: number;
  plate_type: string;               // 'pair' | 'single' | 'standalone'
  heroes: string[];                 // decision dish(es); the support carb is an editable staple
  hero_dish_ids: (string | null)[]; // parallel to heroes (catalogue dish ids); for feedback
  support_carb: string | null;
  support_carb_dish_id: string | null;
  total_mins: number | null;        // primary hero prep time
  calories: number | null;
  difficulty: string | null;        // Easy | Medium | Hard
  tags: string[];                   // display hashtags (cuisine / category / diet)
  image_public_id: string | null;   // primary hero's Cloudinary public_id (null if unseeded)
  plate_score: number;
  why: string;                      // explainability string
  explain: Record<string, unknown>;
  // RFC-CALIB-001: set only in calibration mode ("expected_positive" | "planted_negative").
  // Data for the client to echo back on /v1/feedback — never rendered to the user.
  cell_role: string | null;
};
export type RecommendContext = { slot: string; date?: string; modes?: string[]; calorie_target?: number };
export type ThetaStamp = {
  blend: number; income_band: string; income_conf: number; time_route: string;
  effort_ceiling: number; adventurousness: number; rho_disc: number; spice_ceiling: number;
  season: string; is_migrant: boolean;
  diet: string; // RFC-DIETFILTER-001: gates the meal-type filter UI (hidden for veg)
};
export type RecommendResponse = {
  pull_id: string;
  config_stamp: string;
  theta: ThetaStamp;
  plates: Plate[];
  warnings: string[];
};
// Session Meal-Type Filter values (RFC-DIETFILTER-001) — tighten-only narrowing of the
// onboarding diet ceiling for a single pull, never persisted.
export type SessionDietScope = 'ALL' | 'VEG' | 'EGG' | 'NON_VEG';
// `profile` lets a caller pass the onboarding answers inline (the dev path) to get dishes
// BEFORE the profile is persisted — used by the Final Dish grid, which runs mid-onboarding.
// When omitted it's dropped from the body, so the server uses the stored-profile (user_id) path.
// `mode`: 'recommend' (default) | 'calibration' (RFC-CALIB-001 — the cold-start grid).
// `cuisineGroups`: RFC-CUISINE-001 — session-scoped soft preference (never persisted); omit or
// pass [] for no preference.
// `sessionDietScope`: RFC-DIETFILTER-001 — session-scoped hard narrowing (never persisted);
// omit for 'ALL' (no narrowing). An out-of-range value for the caller's diet is rejected
// server-side and silently defaults to ALL for this pull (see RecommendResponse.warnings).
export function getRecommendation(
  userId: string | null,
  context: RecommendContext,
  k = 7,
  profile?: Record<string, unknown> | null,
  mode: 'recommend' | 'calibration' = 'recommend',
  cuisineGroups?: string[],
  sessionDietScope: SessionDietScope = 'ALL',
): Promise<ApiResult<RecommendResponse>> {
  return postJson<RecommendResponse>('/v1/recommend', {
    user_id: userId, context, k, profile, mode, cuisine_groups: cuisineGroups,
    session_diet_scope: sessionDietScope,
  });
}

// POST /v1/feedback — behavioural signals. event_source: calibration|selection|adhoc_filter|cooked.
// `select` promotes a chosen plate into meal_plan_entry.
// ⚠ BLOCKED until /v1/recommend returns dish/plate IDs: dish_id, source_plate_id, and the
// select.*_dish_id fields are server UUIDs the client doesn't have (Plate returns only names).
// Foundation only; not called yet — see the backend to-do to expose IDs on the Plate.
export type FeedbackSelect = {
  plate_type?: string;
  hero_dish_id?: string;
  pair_dish_id?: string;
  support_carb_dish_id?: string;
  state?: string; // default 'selected'
};
export type FeedbackRequest = {
  user_id: string;
  event_source: string;
  dish_id?: string;
  source_plate_id?: string;
  slot?: string;
  plan_date?: string;
  strength?: string; // soft | hard | seed | contextual
  payload?: Record<string, unknown>;
  select?: FeedbackSelect;
};
export type FeedbackResponse = { signal_id: string; meal_plan_entry_id?: string };
export function sendFeedback(req: FeedbackRequest): Promise<ApiResult<FeedbackResponse>> {
  return postJson<FeedbackResponse>('/v1/feedback', req);
}

// GET /v1/cuisines — live cuisine_group master (active rows, display_order) for the Plan
// filter (RFC-CUISINE-002). No static mirror; retiring a group server-side drops it here too.
export type CuisineGroup = { slug: string; display_name: string };
export type CuisinesResponse = { groups: CuisineGroup[] };
export function getCuisines(): Promise<ApiResult<CuisinesResponse>> {
  return getJson<CuisinesResponse>('/v1/cuisines');
}

// POST /v1/analytics — raw UX telemetry (analytics_event), engine-inert in v1. Kept separate
// from sendFeedback (trusted signals). v1 uses event_type='like'; dislike stays dormant.
export type AnalyticsResponse = { event_id: string };
export function sendAnalytics(
  userId: string,
  eventType: string,
  opts?: { screen?: string; dishId?: string; properties?: Record<string, unknown> },
): Promise<ApiResult<AnalyticsResponse>> {
  return postJson<AnalyticsResponse>('/v1/analytics', {
    user_id: userId,
    event_type: eventType,
    screen: opts?.screen,
    dish_id: opts?.dishId,
    properties: opts?.properties,
  });
}
