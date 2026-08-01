/**
 * Crash reporting (Sentry). Off by default — SENTRY_DSN="" in src/config.ts soft-disables
 * this with no error, same convention as CLOUDINARY_CLOUD_NAME, so the app runs fine before
 * a Sentry project exists. Call initErrorReporting() once, at the top of the root layout,
 * before anything renders.
 */
import * as Sentry from '@sentry/react-native';
import { SENTRY_DSN } from '@/config';

export function initErrorReporting() {
  if (!SENTRY_DSN) return;
  Sentry.init({
    dsn: SENTRY_DSN,
    sendDefaultPii: false, // never auto-send user PII (matches the logging spec's no-PII rule)
    tracesSampleRate: 0,   // v1: crash/error reporting only, no performance tracing yet
  });
}

// Re-exported so the root layout doesn't need a second import for the fallback UI wrapper.
export { ErrorBoundary } from '@sentry/react-native';
