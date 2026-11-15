import { auth } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Allowlist of permitted first path segments — prevents open-relay abuse
const ALLOWED_PREFIXES = new Set([
  "folders",
  "search",
  "chat",
  "users",
  "lemonsqueezy",
]);

type Params = { path: string[] };

async function handler(
  req: NextRequest,
  { params }: { params: Promise<Params> }
) {
  const { path } = await params;
  if (!path.length || !ALLOWED_PREFIXES.has(path[0])) {
    return new NextResponse("Not found", { status: 404 });
  }
  const joined = path.join("/");
  const url = `${API_URL}/api/${joined}${req.nextUrl.search}`;

  const body =
    req.method !== "GET"
      ? await req.text() || undefined
      : undefined;

  // Forward Clerk session token if the user is authenticated
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  try {
    const { getToken } = await auth();
    const token = await getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  } catch {
    // Not authenticated — continue as anonymous
  }

  const upstream = await fetch(url, {
    method: req.method,
    headers,
    body,
  });

  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204 });
  }

  const text = await upstream.text();
  return new NextResponse(text, {
    status: upstream.status,
    headers: { "Content-Type": "application/json" },
  });
}

export { handler as GET, handler as POST, handler as DELETE };
