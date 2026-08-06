// ============================================================
//  GHAR APP CONFIG — edit ONLY the API_BASE_URL line below
// ============================================================
//  Find the value: on your Mac run  ipconfig getifaddr en0
//  (or en1 if blank). Then set http://<that-address>:8080
//  Never use "localhost" (phone reads that as itself, not the Mac).
// ============================================================

// THE ONE LINE YOU EDIT WHEN YOU CHANGE NETWORKS:
export const API_BASE_URL = "https://ghar-api-seven.vercel.app";

// Your Cloudinary cloud name (find it at cloudinary.com → Dashboard → "Cloud name").
// Leave it "" until the dish photos are uploaded — the app then shows plain tiles, no error.
// Once set, dish photos appear automatically on the Plan page.
export const CLOUDINARY_CLOUD_NAME = "dylo8xspn";

// Your Sentry DSN (find it at sentry.io → your project → Settings → Client Keys (DSN)).
// Leave it "" until you've created a Sentry project — crash reporting just stays off, no error.
// Once set, JS crashes + unhandled errors are reported automatically (requires a native
// rebuild, not just a reload — this touches app.json's native plugin config).
export const SENTRY_DSN = "";

// ---- leave below as-is ----
export const API = {
  onboarding: `${API_BASE_URL}/v1/onboarding`,
  recommend:  `${API_BASE_URL}/v1/recommend`,
  feedback:   `${API_BASE_URL}/v1/feedback`,
  modes:      `${API_BASE_URL}/v1/modes`,
  health:     `${API_BASE_URL}/health`,
};
