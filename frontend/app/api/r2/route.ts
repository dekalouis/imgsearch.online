import { NextRequest, NextResponse } from "next/server";

const R2_URL = process.env.NEXT_PUBLIC_R2_PUBLIC_URL ?? "";

// Constrain proxy to the two known key shapes — prevents open-relay abuse
const KEY_PATTERN =
  /^folders\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_(preview|thumbnail)\.webp$/;

export async function GET(req: NextRequest) {
  const key = req.nextUrl.searchParams.get("key");
  if (!key) return new NextResponse("Missing key", { status: 400 });
  if (!KEY_PATTERN.test(key)) return new NextResponse("Invalid key", { status: 400 });

  if (!R2_URL) {
    console.error("[r2-proxy] NEXT_PUBLIC_R2_PUBLIC_URL is not set");
    return new NextResponse("R2 URL not configured", { status: 500 });
  }

  const url = `${R2_URL}/${key}`;

  let res: Response;
  try {
    res = await fetch(url);
  } catch (err) {
    console.error("[r2-proxy] fetch error", err);
    return new NextResponse("Fetch failed", { status: 500 });
  }

  if (!res.ok) {
    console.error("[r2-proxy] upstream error", res.status, await res.text().catch(() => ""));
    return new NextResponse("Upstream error", { status: res.status });
  }

  const buffer = await res.arrayBuffer();
  const contentType = res.headers.get("content-type") ?? "application/octet-stream";

  return new NextResponse(buffer, {
    headers: { "Content-Type": contentType },
  });
}
