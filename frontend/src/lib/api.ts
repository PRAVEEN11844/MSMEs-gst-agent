/**
 * Centralized API URL builder for FinSight frontend.
 *
 * - In local development (when VITE_API_BASE_URL is unset/empty), returns relative
 *   `/api/...` paths so Vite's dev proxy forwards requests to `http://localhost:8000`.
 * - In production (Netlify), set `VITE_API_BASE_URL` to your deployed Render backend URL
 *   (e.g., `https://finsight-backend.onrender.com`).
 */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "")
  .trim()
  .replace(/\/+$/, "");

export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}
