"use client";

import { useCallback, useEffect, useRef, useState } from "react";

// Same origin in production (FastAPI serves this app). "next dev" talks to the API on port 8000.
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

/** Clear this tab's login and go to the login page. The login lives in sessionStorage, so two tabs can hold two accounts. */
export function clearAuthAndRedirectToLogin(expired = false) {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("person");
  if (!window.location.pathname.startsWith("/login")) window.location.assign(expired ? "/login/?expired=1" : "/login/");
}

export async function apiRequest<T = any>(endpoint: string, method = "GET", body?: unknown): Promise<T> {
  const token = sessionStorage.getItem("access_token");
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1${endpoint}`, {
      method,
      headers: {
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("We can't reach CURA right now. Check your connection and try again.", 0);
  }
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !endpoint.startsWith("/auth/login")) clearAuthAndRedirectToLogin(true);
    throw new ApiError(typeof data?.detail === "string" ? data.detail : "Something went wrong. Please try again.", response.status);
  }
  return data as T;
}

/** Load an endpoint and, with an interval, keep it fresh while the tab is visible. */
export function useApi<T = any>(endpoint: string | null, everyMs = 0) {
  const [state, setState] = useState<{ key: string | null; data: T | null; error: string }>({ key: null, data: null, error: "" });
  const latest = useRef(0);

  const reload = useCallback(async () => {
    if (!endpoint) return;
    const turn = ++latest.current;
    try {
      const data = await apiRequest<T>(endpoint);
      if (turn === latest.current) setState({ key: endpoint, data, error: "" });
    } catch (e) {
      if (turn === latest.current) setState((s) => ({ key: endpoint, data: s.key === endpoint ? s.data : null, error: (e as Error).message }));
    }
  }, [endpoint]);

  useEffect(() => {
    reload();
    if (!everyMs) return;
    const tick = () => document.visibilityState === "visible" && reload();
    const timer = setInterval(tick, everyMs);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [reload, everyMs]);

  const setData = useCallback((data: T) => {
    latest.current++; // a slower poll must not overwrite what we just saved
    setState({ key: endpoint, data, error: "" });
  }, [endpoint]);

  const fresh = state.key === endpoint;
  return { data: fresh ? state.data : null, error: fresh ? state.error : "", loading: !fresh, reload, setData };
}
