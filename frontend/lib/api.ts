const API = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");
let sessionRequest: Promise<string> | undefined;

function reviewerMode() {
  return typeof document !== "undefined" && document.documentElement.dataset.reviewer === "required";
}

export function apiUrl(path: string) {
  if (reviewerMode() && path.startsWith("/api/v1/")) return path.replace("/api/v1/", "/api/reviewer/");
  if (!API) throw new Error("Set NEXT_PUBLIC_API_BASE_URL for this deployment.");
  return `${API}${path}`;
}

export async function decode<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : undefined;
    throw new Error(detail || `Request failed (HTTP ${response.status}).`);
  }
  return response.json() as Promise<T>;
}

async function session() {
  const token = sessionStorage.getItem("shc-session");
  if (token) return token;
  sessionRequest ??= fetch(apiUrl("/api/v1/session"), { method: "POST" })
    .then(decode<{ token: string }>)
    .then(({ token }) => {
      sessionStorage.setItem("shc-session", token);
      return token;
    })
    .finally(() => { sessionRequest = undefined; });
  return sessionRequest;
}

async function request(path: string, init: RequestInit, owned: boolean) {
  const headers = new Headers(init.headers);
  const protectedMode = reviewerMode();
  if (owned && !protectedMode) headers.set("X-Migration-Session", await session());
  const response = await fetch(apiUrl(`/api/v1${path}`), { ...init, headers, cache: "no-store" });
  if (protectedMode && response.status === 401) window.location.replace("/login?expired=1");
  return response;
}

export async function api<T>(path: string, init: RequestInit = {}, owned = true) {
  return decode<T>(await request(path, init, owned));
}

export async function download(job: string, artifact: string) {
  const response = await request(`/migrations/${job}/download/${artifact}`, {}, true);
  if (!response.ok) await decode(response);
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = artifact;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
