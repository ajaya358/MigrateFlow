import { NextRequest, NextResponse } from "next/server";
import { reviewerHeaders, reviewerRequired, sessionCookie, upstreamUrl } from "@/lib/reviewer";

export async function proxy(request: NextRequest) {
  if (!reviewerRequired()) return NextResponse.next();
  const token = request.cookies.get(sessionCookie)?.value;
  if (token) {
    try {
      const result = await fetch(upstreamUrl("/api/v1/auth/status"), {
        headers: reviewerHeaders(token), cache: "no-store", redirect: "error",
        signal: AbortSignal.timeout(50_000),
      });
      if (result.ok) {
        const response = NextResponse.next();
        response.headers.set("Cache-Control", "private, no-store");
        return response;
      }
      if (result.status !== 401) return unavailable();
    } catch {
      return unavailable();
    }
  }
  const url = new URL("/login", request.url);
  if (token) url.searchParams.set("expired", "1");
  const response = NextResponse.redirect(url);
  if (token) response.cookies.delete(sessionCookie);
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

function unavailable() {
  return new NextResponse("The reviewer service is temporarily unavailable. Please try again.", {
    status: 503, headers: { "Cache-Control": "private, no-store" },
  });
}

export const config = { matcher: ["/", "/migrations", "/records", "/quality", "/reports", "/documentation"] };
