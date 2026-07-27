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
): Promise<ApiResult<OnboardingResponse>> {
  return postJson<OnboardingResponse>('/v1/onboarding', { user_id: userId, profile });
}

// POST /v1/recommend — ranked plates for ONE meal slot (call once per slot for a day).
// NOTE: Plate has no time/calories/complexity/hashtags yet — the Plan degrades those fields
// until the backend surfaces dish metadata (catalogue + dish_macro) on this response.
export type Plate = {
  rank: number;
  plate_type: string;               // 'pair' | 'single' | 'standalone'
  heroes: string[];                 // decision dish(es); the support carb is an editable staple
  support_carb: string | null;
  plate_score: number;
  why: string;                      // explainability string
  explain: Record<string, unknown>;
};
export type RecommendContext = { slot: string; date?: string; modes?: string[]; calorie_target?: number };
export type RecommendResponse = {
  pull_id: string;
  config_stamp: string;
  theta: Record<string, unknown>;
  plates: Plate[];
  warnings: string[];
};
export function getRecommendation(
  userId: string | null,
  context: RecommendContext,
  k = 7,
): Promise<ApiResult<RecommendResponse>> {
  return postJson<RecommendResponse>('/v1/recommend', { user_id: userId, context, k });
}
