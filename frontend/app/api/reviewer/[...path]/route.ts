import { NextRequest, NextResponse } from "next/server";
import { reviewerHeaders, reviewerRequired, sameOrigin, sessionCookie, upstreamUrl } from "@/lib/reviewer";

const noStore = { "Cache-Control": "private, no-store" };
const routes = {
  GET: /^(auth\/status|config|sample-data|migrations(?:\/[a-f0-9]{32}(?:\/(?:records|anomalies|batches|report|download\/(?:normalized_patients\.csv|normalized_records\.json|failed_records\.json|migration_report\.json)))?)?)$/,
  POST: /^(auth\/(?:login|logout)|migrations(?:\/[a-f0-9]{32}\/run)?)$/,
};

function error(detail: string, status: number) {
  return NextResponse.json({ detail }, { status, headers: noStore });
}

async function forward(request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path.join("/");
  const post = request.method === "POST";
  if (!reviewerRequired() || !(post ? routes.POST : routes.GET).test(path)) return error("Not found", 404);
  if (post && !sameOrigin(request)) return error("Request origin is not allowed", 403);
  const token = request.cookies.get(sessionCookie)?.value;
  if (!token && path !== "auth/login") return error("Reviewer authentication required", 401);
  const headers = new Headers(reviewerHeaders(token));
  const type = request.headers.get("content-type");
  if (type) headers.set("Content-Type", type);
  const cookieOptions = {
    httpOnly: true, sameSite: "lax" as const, secure: process.env.VERCEL === "1" ||
      request.nextUrl.protocol === "https:", path: "/",
  };

  try {
    const url = upstreamUrl(`/api/v1/${path}`);
    if (path === "migrations" && post) url.search = request.nextUrl.search;
    const upstream = await fetch(url, {
      method: request.method, headers, body: post ? await request.arrayBuffer() : undefined,
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(55_000),
    });
    if (path === "auth/login" && upstream.ok) {
      const { token: issued, expires_in: maxAge } = await upstream.json();
      const response = NextResponse.json({ username: "reviewer" }, { headers: noStore });
      response.cookies.set(sessionCookie, issued, { ...cookieOptions, maxAge });
      return response;
    }
    const response = new NextResponse(upstream.body, { status: upstream.status, headers: noStore });
    for (const name of ["content-type", "content-disposition"]) {
      const value = upstream.headers.get(name);
      if (value) response.headers.set(name, value);
    }
    if ((upstream.status === 401 && path !== "auth/login") || (path === "auth/logout" && upstream.ok)) {
      response.cookies.set(sessionCookie, "", { ...cookieOptions, maxAge: 0 });
    }
    return response;
  } catch {
    return error("The reviewer service is temporarily unavailable. Please try again.", 503);
  }
}

export { forward as GET, forward as POST };
