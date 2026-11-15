import { clerkMiddleware } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";
import type { NextFetchEvent } from "next/server";

const STAGING_COOKIE = "staging_auth";
const STAGING_PATH = "/staging-gate";

// Instantiate the Clerk handler once so we can call it after the gate check
const clerk = clerkMiddleware();

export default function middleware(request: NextRequest, event: NextFetchEvent) {
  const stagingPassword = process.env.STAGING_PASSWORD;

  if (stagingPassword) {
    const { pathname } = request.nextUrl;

    const isBypassed =
      pathname === STAGING_PATH ||
      pathname === "/api/staging-auth" ||
      pathname.startsWith("/_next") ||
      pathname.startsWith("/sso-callback") ||
      pathname.startsWith("/sign-in") ||
      pathname.startsWith("/sign-up");

    if (!isBypassed) {
      const cookie = request.cookies.get(STAGING_COOKIE);
      if (cookie?.value !== stagingPassword) {
        const url = request.nextUrl.clone();
        url.pathname = STAGING_PATH;
        url.searchParams.set(
          "from",
          pathname.startsWith(STAGING_PATH) ? "/" : pathname
        );
        return NextResponse.redirect(url);
      }
    }
  }

  return clerk(request, event);
}

export const config = {
  matcher: [
    // Skip Next.js internals and static files
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    // Always run for API routes
    "/(api|trpc)(.*)",
  ],
};
