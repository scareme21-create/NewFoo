// ============================================================
//  GHAR APP CONFIG — edit ONLY the API_BASE_URL line below
// ============================================================
//  Find the value: on your Mac run  ipconfig getifaddr en0
//  (or en1 if blank). Then set http://<that-address>:8080
//  Never use "localhost" (phone reads that as itself, not the Mac).
// ============================================================

// THE ONE LINE YOU EDIT WHEN YOU CHANGE NETWORKS:
export const API_BASE_URL = "http://192.168.1.5:8080";

// Your Cloudinary cloud name (find it at cloudinary.com → Dashboard → "Cloud name").
// Leave it "" until the dish photos are uploaded — the app then shows plain tiles, no error.
// Once set, dish photos appear automatically on the Plan page.
export const CLOUDINARY_CLOUD_NAME = "dylo8xspn";

// ---- leave below as-is ----
export const API = {
  onboarding: `${API_BASE_URL}/v1/onboarding`,
  recommend:  `${API_BASE_URL}/v1/recommend`,
  feedback:   `${API_BASE_URL}/v1/feedback`,
  modes:      `${API_BASE_URL}/v1/modes`,
  health:     `${API_BASE_URL}/health`,
};
