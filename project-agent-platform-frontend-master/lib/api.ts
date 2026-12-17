// Windows resolves "localhost" to ::1 first; uvicorn listens on 127.0.0.1 only,
// so every request stalls ~2s on the failed IPv6 attempt.
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(
  /^(https?:\/\/)localhost(?=[:/]|$)/,
  (_match, scheme: string) => `${scheme}127.0.0.1`
);

interface RequestOptions extends RequestInit {
  requireAuth?: boolean;
  organizationId?: string | null;
}

let redirectingToLogin = false;

/** Clear stored auth and send the user to login (once per expiry wave). */
export function clearAuthAndRedirectToLogin() {
  if (typeof window === "undefined") return;
  try {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    localStorage.removeItem("active_org");
  } catch {
    /* ignore */
  }
  const path = window.location.pathname || "";
  if (path.startsWith("/auth")) return;
  if (redirectingToLogin) return;
  redirectingToLogin = true;
  window.location.assign("/auth/login");
}

function isUnauthorized(status: number, body: unknown): boolean {
  if (status === 401) return true;
  // Some proxies/gateways surface expiry as 403 with an auth detail
  if (status !== 403 || !body || typeof body !== "object") return false;
  const detail = String((body as { detail?: unknown; message?: unknown }).detail
    ?? (body as { message?: unknown }).message
    ?? "").toUpperCase();
  return (
    detail.includes("TOKEN") ||
    detail.includes("EXPIRED") ||
    detail.includes("NOT AUTHENTICATED") ||
    detail.includes("INVALID")
  );
}

export async function apiRequest(endpoint: string, options: RequestOptions = {}) {
  const { requireAuth = true, organizationId = null, headers = {}, ...rest } = options;

  const requestHeaders = new Headers(headers);
  // FormData must set its own multipart boundary — never force JSON on uploads
  const isFormData =
    typeof FormData !== "undefined" && rest.body instanceof FormData;
  if (!isFormData && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (isFormData) {
    requestHeaders.delete("Content-Type");
  }

  if (requireAuth) {
    const token = localStorage.getItem("access_token");
    if (token) {
      requestHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  if (organizationId) {
    requestHeaders.set("X-Organization-Id", organizationId);
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...rest,
    headers: requestHeaders,
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    if (requireAuth && isUnauthorized(response.status, data)) {
      clearAuthAndRedirectToLogin();
      throw new Error(
        typeof data?.detail === "string"
          ? data.detail
          : data?.message || "Session expired. Please sign in again."
      );
    }
    throw new Error(data?.message || data?.detail || "An API error occurred");
  }

  return data;
}
