import { randomBytes, timingSafeEqual } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";

type AuthProduct = "scout" | "constructive";
type SessionTokens = { access_token: string; refresh_token: string };

function authProduct(request: NextRequest): AuthProduct | null {
  const product = (request.headers.get("x-auth-product") ?? process.env.APP_PRODUCT ?? "scout").trim().toLowerCase();
  return product === "scout" || product === "constructive" ? product : null;
}

function authScope(request: NextRequest): string | null {
  const scope = (request.headers.get("x-auth-scope") ?? "base").trim().toLowerCase();
  return /^[a-z0-9_-]{1,40}$/.test(scope) ? scope : null;
}

function cookieNames(product: AuthProduct, scope: string) {
  const prefix = `${product}_${scope}`;
  return { session: `${prefix}_session`, refresh: `${prefix}_refresh`, csrf: `${prefix}_csrf` };
}

function cookieOptions(request: NextRequest, maxAge: number, httpOnly: boolean) {
  const basePath = process.env.APP_BASE_PATH ?? process.env.NEXT_PUBLIC_APP_BASE_PATH ?? "/scout";
  const forwardedProto = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim();
  return {
    httpOnly,
    secure: process.env.NODE_ENV === "production" || request.nextUrl.protocol === "https:" || forwardedProto === "https",
    sameSite: "lax" as const,
    path: basePath.startsWith("/") ? basePath : `/${basePath}`,
    maxAge,
  };
}

function clearSessionCookies(response: NextResponse, request: NextRequest, product: AuthProduct, scope: string) {
  const names = cookieNames(product, scope);
  for (const name of Object.values(names)) {
    response.cookies.set(name, "", { ...cookieOptions(request, 0, name !== names.csrf), expires: new Date(0) });
  }
}

function attachSessionCookies(response: NextResponse, request: NextRequest, product: AuthProduct, scope: string, tokens: SessionTokens) {
  const names = cookieNames(product, scope);
  response.cookies.set(names.session, tokens.access_token, cookieOptions(request, 30 * 60, true));
  response.cookies.set(names.refresh, tokens.refresh_token, cookieOptions(request, 30 * 24 * 60 * 60, true));
  response.cookies.set(names.csrf, randomBytes(32).toString("hex"), cookieOptions(request, 30 * 24 * 60 * 60, false));
}

function sameToken(left: string | undefined, right: string | undefined): boolean {
  if (!left || !right) return false;
  const a = Buffer.from(left);
  const b = Buffer.from(right);
  return a.length === b.length && timingSafeEqual(a, b);
}

function json(data: unknown, status = 200) {
  return NextResponse.json(data, { status, headers: { "cache-control": "no-store" } });
}

async function readJson(response: Response): Promise<Record<string, unknown>> {
  try {
    const payload = await response.json();
    return payload && typeof payload === "object" ? payload as Record<string, unknown> : {};
  } catch {
    return {};
  }
}

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const route = path.join("/");
  const backend = process.env.INTERNAL_API_URL ?? "http://localhost:8000";
  const product = authProduct(request);
  const scope = authScope(request);
  if (!product || !scope) return json({ detail: "Invalid authentication scope" }, 400);

  const names = cookieNames(product, scope);
  const sessionToken = request.cookies.get(names.session)?.value;
  const refreshToken = request.cookies.get(names.refresh)?.value;
  const isSafeMethod = ["GET", "HEAD", "OPTIONS"].includes(request.method);
  const isLogin = request.method === "POST" && route === "auth/login";
  const isRefresh = request.method === "POST" && route === "auth/refresh";
  const isLogout = request.method === "POST" && route === "auth/logout";
  const isPioneerRegistration = request.method === "POST" && route === "customer/pioneer01/register";

  if (sessionToken && !isSafeMethod && !isLogin && !sameToken(request.cookies.get(names.csrf)?.value, request.headers.get("x-csrf-token") ?? undefined)) {
    return json({ detail: "CSRF token missing or invalid" }, 403);
  }

  const upstreamHeaders = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) upstreamHeaders.set("content-type", contentType);
  upstreamHeaders.set("x-auth-product", product);
  upstreamHeaders.set("x-auth-scope", scope);
  const fileName = request.headers.get("x-file-name");
  if (fileName) upstreamHeaders.set("x-file-name", fileName);

  if (isLogin) {
    const upstream = await fetch(`${backend}/api/${route}`, {
      method: "POST",
      headers: upstreamHeaders,
      body: await request.arrayBuffer(),
      cache: "no-store",
    });
    const payload = await readJson(upstream);
    if (!upstream.ok) return json(payload, upstream.status);
    const { access_token, refresh_token, ...publicPayload } = payload;
    if (typeof access_token !== "string" || typeof refresh_token !== "string") {
      return json({ detail: "Authentication service returned an incomplete session" }, 502);
    }
    const response = json(publicPayload, upstream.status);
    attachSessionCookies(response, request, product, scope, { access_token, refresh_token });
    return response;
  }

  if (isRefresh) {
    if (!refreshToken) {
      const response = json({ detail: "Refresh session expired" }, 401);
      clearSessionCookies(response, request, product, scope);
      return response;
    }
    upstreamHeaders.set("content-type", "application/json");
    const upstream = await fetch(`${backend}/api/${route}`, {
      method: "POST",
      headers: upstreamHeaders,
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
    });
    const payload = await readJson(upstream);
    if (!upstream.ok || typeof payload.access_token !== "string" || typeof payload.refresh_token !== "string") {
      const response = json({ detail: "Refresh session expired" }, upstream.ok ? 502 : upstream.status);
      clearSessionCookies(response, request, product, scope);
      return response;
    }
    const response = json({ ok: true });
    attachSessionCookies(response, request, product, scope, {
      access_token: payload.access_token,
      refresh_token: payload.refresh_token,
    });
    return response;
  }

  const authorization = sessionToken ? `Bearer ${sessionToken}` : request.headers.get("authorization");
  if (authorization) upstreamHeaders.set("authorization", authorization);
  const query = request.nextUrl.search;
  const upstream = await fetch(`${backend}/api/${route}${query}`, {
    method: request.method,
    headers: upstreamHeaders,
    body: isSafeMethod ? undefined : await request.arrayBuffer(),
    cache: "no-store",
  });

  if ((isLogout || isPioneerRegistration) && upstream.headers.get("content-type")?.includes("application/json")) {
    const payload = await readJson(upstream);
    if (isLogout) {
      const response = json(payload, upstream.status);
      clearSessionCookies(response, request, product, scope);
      return response;
    }
    if (upstream.ok && typeof payload.access_token === "string" && typeof payload.refresh_token === "string") {
      const { access_token, refresh_token, ...publicPayload } = payload;
      const response = json(publicPayload, upstream.status);
      attachSessionCookies(response, request, product, scope, { access_token, refresh_token });
      return response;
    }
    return json(payload, upstream.status);
  }

  return new NextResponse(upstream.body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "cache-control": "no-store",
    },
  });
}

export { proxy as GET, proxy as POST, proxy as PATCH, proxy as PUT, proxy as DELETE };
