import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const BACKEND = process.env.NEXT_PUBLIC_API_PROXY || "http://127.0.0.1:8000";

function timeoutFor(path: string[]) {
  if (path[0] === "chat") return 120000;
  if (path[0] === "speech") return 120000;
  return 12000;
}

function cookieNameValue(header: string) {
  const pair = (header.split(";")[0] || "").trim();
  const eq = pair.indexOf("=");
  if (eq < 0) return null;
  return { name: pair.slice(0, eq).trim(), value: pair.slice(eq + 1).trim() };
}

async function storeCookies(from: Response) {
  const jar = await cookies();
  const listed = typeof from.headers.getSetCookie === "function" ? from.headers.getSetCookie() : [];
  const raw = listed.length ? listed : [from.headers.get("set-cookie") || ""];
  for (const header of raw) {
    if (!header) continue;
    const parsed = cookieNameValue(header);
    if (!parsed) continue;
    const lower = header.toLowerCase();
    if (!parsed.value || lower.includes("max-age=0")) {
      jar.delete(parsed.name);
      continue;
    }
    const maxAgeMatch = header.match(/max-age=(\d+)/i);
    jar.set(parsed.name, parsed.value, {
      httpOnly: true,
      path: "/",
      sameSite: "lax",
      secure: false,
      maxAge: maxAgeMatch ? Number(maxAgeMatch[1]) : 60 * 60 * 8,
    });
  }
}

async function proxy(req: NextRequest, path: string[]) {
  const target = `${BACKEND}/api/${path.join("/")}${req.nextUrl.search}`;
  const headers = new Headers();
  const cookie = req.headers.get("cookie");
  if (cookie) headers.set("cookie", cookie);
  const contentType = req.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  const accept = req.headers.get("accept");
  if (accept) headers.set("accept", accept);

  const method = req.method.toUpperCase();
  const body = method === "GET" || method === "HEAD" ? undefined : await req.arrayBuffer();

  try {
    const res = await fetch(target, {
      method,
      headers,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutFor(path)),
    });
    try {
      await storeCookies(res);
    } catch {
      // NextResponse Set-Cookie copy below is the fallback.
    }
    const responseType = res.headers.get("content-type") || "";
    if (responseType.includes("text/event-stream") && res.body) {
      const out = new NextResponse(res.body, { status: res.status });
      out.headers.set("content-type", responseType);
      out.headers.set("cache-control", "no-cache");
      out.headers.set("connection", "keep-alive");
      out.headers.set("x-accel-buffering", "no");
      return out;
    }
    const payload = await res.arrayBuffer();
    const out = new NextResponse(payload, { status: res.status });
    if (responseType) out.headers.set("content-type", responseType);
    const listed = typeof res.headers.getSetCookie === "function" ? res.headers.getSetCookie() : [];
    for (const header of listed) {
      out.headers.append("set-cookie", header);
    }
    return out;
  } catch {
    return NextResponse.json(
      {
        error: {
          message: "Backend is not running. In the project folder run: python -m backend.main",
        },
      },
      { status: 502 },
    );
  }
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path || []);
}

export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path || []);
}

export async function PUT(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path || []);
}

export async function PATCH(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path || []);
}

export async function DELETE(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  return proxy(req, path || []);
}
