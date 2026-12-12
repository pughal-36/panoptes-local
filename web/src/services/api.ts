import type {
  AuthUser,
  HealthStatus,
  InspectionDetail,
  InspectionSummary,
  PackagingPreset,
  RulesResponse,
  ScanResult,
} from "@/types/panoptes";

const DEFAULT_API_BASE = "http://localhost:8000";
const TOKEN_STORAGE_KEY = "panoptes_auth_token";

export function getApiBaseUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (envUrl) {
    return envUrl.replace(/\/+$/, "");
  }
  return DEFAULT_API_BASE;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(message: string, status = 500, detail?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail ?? message;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
  skipAuth?: boolean;
}

async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { timeoutMs = 30000, skipAuth = false, headers, ...init } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const mergedHeaders = new Headers(headers);
  if (!skipAuth) {
    const token = getStoredToken();
    if (token && !mergedHeaders.has("Authorization")) {
      mergedHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  try {
    const res = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      headers: mergedHeaders,
      signal: controller.signal,
    });

    if (!res.ok) {
      let message = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (typeof errBody?.detail === "string") {
          message = errBody.detail;
        } else if (typeof errBody?.error === "string") {
          message = errBody.error;
        } else if (typeof errBody?.message === "string") {
          message = errBody.message;
        }
      } catch {
        // Use HTTP status fallback
      }
      throw new ApiError(message, res.status);
    }

    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("Request timed out while waiting for the Panoptes API.", 408);
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Unable to reach the Panoptes API server.",
      0
    );
  } finally {
    clearTimeout(timer);
  }
}

export function resolveApiAssetUrl(relativeOrAbsolutePath?: string | null): string | null {
  if (!relativeOrAbsolutePath) return null;
  if (/^https?:\/\//i.test(relativeOrAbsolutePath)) return relativeOrAbsolutePath;
  const clean = relativeOrAbsolutePath.startsWith("/")
    ? relativeOrAbsolutePath
    : `/${relativeOrAbsolutePath}`;
  return `${getApiBaseUrl()}${clean}`;
}

export async function fetchAuthorizedBlobUrl(assetPath: string): Promise<string> {
  const url = resolveApiAssetUrl(assetPath);
  if (!url) throw new ApiError("Missing asset path", 400);
  const token = getStoredToken();
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(url, { headers });
  if (!res.ok) {
    throw new ApiError(`Unable to load file (${res.status})`, res.status);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function getHealth(): Promise<HealthStatus> {
  return apiFetch<HealthStatus>("/api/health", { timeoutMs: 5000, skipAuth: true });
}

export async function getRules(): Promise<RulesResponse> {
  return apiFetch<RulesResponse>("/api/rules", { skipAuth: true });
}

export async function getPresets(): Promise<PackagingPreset[]> {
  return apiFetch<PackagingPreset[]>("/api/presets", { skipAuth: true });
}

export async function getInspections(): Promise<InspectionSummary[]> {
  return apiFetch<InspectionSummary[]>("/api/inspections");
}

export async function getInspectionDetail(id: number | string): Promise<InspectionDetail> {
  return apiFetch<InspectionDetail>(`/api/inspections/${id}`);
}

export async function deleteInspection(id: number): Promise<{ status: string }> {
  return apiFetch<{ status: string }>(`/api/inspections/${id}`, { method: "DELETE" });
}

export async function clearAllInspections(): Promise<{ status: string; message: string }> {
  return apiFetch<{ status: string; message: string }>("/api/inspections/clear/all", {
    method: "DELETE",
  });
}

export async function scanPackage(formData: FormData): Promise<ScanResult> {
  return apiFetch<ScanResult>("/api/scan", {
    method: "POST",
    body: formData,
    timeoutMs: 120000,
  });
}

export async function dispatchNotice(payload: {
  case_id: string;
  sender_id: string;
  recipient_type: string;
  recipient_contact: string;
}): Promise<{
  status: string;
  reference_id: string;
  case_id: string;
  timestamp: string;
  message: string;
}> {
  const fd = new FormData();
  fd.append("case_id", payload.case_id);
  fd.append("sender_id", payload.sender_id);
  fd.append("recipient_type", payload.recipient_type);
  fd.append("recipient_contact", payload.recipient_contact);
  return apiFetch("/api/complaints/dispatch", { method: "POST", body: fd });
}

export async function askAdvisor(query: string, sessionId = "web"): Promise<{
  answer: string;
  disclaimer?: string;
}> {
  return apiFetch("/api/advisor/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, session_id: sessionId }),
  });
}

export async function login(username: string, password: string): Promise<{
  access_token: string;
  token_type: string;
  user: AuthUser;
}> {
  return apiFetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
    skipAuth: true,
  });
}

export async function registerCitizen(payload: {
  username: string;
  password: string;
  display_name?: string;
  state?: string;
  district?: string;
}): Promise<{
  access_token: string;
  token_type: string;
  user: AuthUser;
}> {
  return apiFetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    skipAuth: true,
  });
}

export async function getCurrentUser(): Promise<AuthUser> {
  return apiFetch<AuthUser>("/api/auth/me");
}
