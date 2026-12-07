import type { NextRequest } from "next/server";

export const sessionCookie = "migrateflow_reviewer";

export function reviewerRequired() {
  return process.env.VERCEL === "1" || process.env.REVIEWER_AUTH_ENABLED === "true";
}

export function upstreamUrl(path: string) {
  const configured = process.env.MIGRATEFLOW_API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!configured && process.env.VERCEL === "1") {
    throw new Error("The reviewer API origin is missing");
  }
  return new URL(path, configured || "http://localhost:8000");
}

export function sameOrigin(request: NextRequest) {
  const origin = request.headers.get("origin");
  if (!origin) return false;
  if (process.env.REVIEWER_ORIGIN) return origin === process.env.REVIEWER_ORIGIN;
  if (process.env.VERCEL === "1") {
    return [process.env.VERCEL_PROJECT_PRODUCTION_URL, process.env.VERCEL_URL]
      .some((host) => host && origin === `https://${host}`);
  }
  return origin === request.nextUrl.origin;
}

export function reviewerHeaders(token?: string): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {};
}
