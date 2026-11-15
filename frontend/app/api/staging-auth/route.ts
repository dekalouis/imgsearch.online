import { NextRequest, NextResponse } from "next/server";

const STAGING_COOKIE = "staging_auth";

export async function POST(request: NextRequest) {
  const stagingPassword = process.env.STAGING_PASSWORD;
  if (!stagingPassword) {
    return NextResponse.json({ error: "Not a staging environment" }, { status: 404 });
  }

  const rawFrom = request.nextUrl.searchParams.get("from") ?? "/";
  const from =
    rawFrom.startsWith("/") &&
    !rawFrom.startsWith("/staging-gate") &&
    !rawFrom.startsWith("/_staging-gate")
      ? rawFrom
      : "/";

  const formData = await request.formData();
  const password = formData.get("password") as string;

  if (password !== stagingPassword) {
    return NextResponse.redirect(
      new URL(`/staging-gate?from=${encodeURIComponent(from)}&error=1`, request.url),
      { status: 303 }
    );
  }

  const response = NextResponse.redirect(new URL(from, request.url), {
    status: 303,
  });

  response.cookies.set(STAGING_COOKIE, stagingPassword, {
    httpOnly: true,
    secure: true,
    sameSite: "strict",
    path: "/",
    maxAge: 60 * 60 * 8, // 8 hours
  });

  return response;
}
