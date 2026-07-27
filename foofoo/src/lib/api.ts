/**
 * Minimal resilient client for the Ghar meal API (NOT Supabase auth — that's
 * supabase.ts). Adds a timeout and parses the backend's error envelope
 * `{ error: { code, message, request_id } }` (produced by ghar_api's central
 * handlers) so callers get a typed ApiResult instead of raw fetch throws.
 *
 * Network reality: on office/tunnel networks the phone can't reach the Mac-local
 * API, so calls return {ok:false, error.code:'NETWORK'} until you're on home WiFi
 * (API_BASE_URL = the Mac's IP) or the backend is deployed. Callers should degrade
 * gracefully on that.
 */
import { API_BASE_URL } from '@/config';

export type ApiError = { code: string; message: string; requestId?: string };
export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: ApiError };

const DEFAULT_TIMEOUT_MS = 12000;

/** Shared fetch + timeout + error-envelope parsing for GET/POST. */
async function request<T>(path: string, init: RequestInit, timeoutMs: number): Promise<ApiResult<T>> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, { ...init, signal: controller.signal });
    const json = await res.json().catch(() => null);
    if (!res.ok) {
      const err = (json && json.error) || {};
      return {
        ok: false,
        error: {
          code: err.code ?? `HTTP_${res.status}`,
          message: err.message ?? 'Something went wrong. Please try again.',
          requestId: err.request_id,
        },
      };
    }
    return { ok: true, data: json as T };
  } catch (e: unknown) {
    const aborted = e instanceof Error && e.name === 'AbortError';
    return {
      ok: false,
      error: aborted
        ? { code: 'TIMEOUT', message: 'The request timed out. Please try again.' }
        : { code: 'NETWORK', message: 'Could not reach the server. Check your connection.' },
    };
  } finally {
    clearTimeout(timer);
  }
}

export function getJson<T>(path: string, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<ApiResult<T>> {
  return request<T>(path, { method: 'GET' }, timeoutMs);
}

export function postJson<T>(path: string, body: unknown, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<ApiResult<T>> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, timeoutMs);
}
