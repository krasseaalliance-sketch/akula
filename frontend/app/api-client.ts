"use client";

import { appPath } from "./paths";

const appProduct = process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive" ? "constructive" : "scout";
const scopedCoreApi = process.env.NEXT_PUBLIC_YADRO_CORE_API === "1" && process.env.NEXT_PUBLIC_APP_PRODUCT === "core";
function apiPath(path: string, product: AuthProduct): string {
  const coreRequest = product === "scout" && (path.startsWith("/core/") || path.startsWith("/auth/") || path === "/workspaces");
  return appPath(scopedCoreApi && coreRequest ? `/core/api${path}` : `/api${path}`);
}
type AuthProduct = "scout" | "constructive";
let authScope = "base";

export function setAuthScope(scope: string): void {
  authScope = scope.trim().toLowerCase() || "base";
}

function scopedCookieName(suffix: "session" | "csrf", product: AuthProduct): string {
  return `${product}_${authScope}_${suffix}`;
}

function readCsrfToken(product: AuthProduct): string {
  if (typeof document === "undefined") return "";
  const prefix = `${scopedCookieName("csrf", product)}=`;
  const item = document.cookie.split(";").map((part) => part.trim()).find((part) => part.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : "";
}

function requestHeaders(init: RequestInit | undefined, product: AuthProduct): Headers {
  const headers = new Headers(init?.headers);
  headers.set("x-auth-scope", authScope);
  headers.set("x-auth-product", product);
  if (init?.body && !(typeof FormData !== "undefined" && init.body instanceof FormData) && !headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }
  const method = (init?.method ?? (init?.body ? "POST" : "GET")).toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = readCsrfToken(product);
    if (csrf) headers.set("x-csrf-token", csrf);
    if (scopedCoreApi && product === "scout" && typeof document !== "undefined") {
      const coreCsrf = document.cookie.match(/(?:^|;\s*)yadro_core_csrf=([a-f0-9]{64})(?:;|$)/)?.[1];
      if (coreCsrf) headers.set("x-yadro-core-csrf", coreCsrf);
    }
  }
  return headers;
}

async function refreshSession(product: AuthProduct): Promise<boolean> {
  const response = await fetch(apiPath("/auth/refresh", product), {
    method: "POST",
    headers: requestHeaders({ method: "POST" }, product),
    credentials: "same-origin",
    cache: "no-store",
  });
  return response.ok;
}

async function request(path: string, init?: RequestInit, retry = true, product: AuthProduct = path.startsWith("/constructive/") ? "constructive" : appProduct): Promise<Response> {
  const response = await fetch(apiPath(path, product), {
    ...init,
    headers: requestHeaders(init, product),
    credentials: "same-origin",
    cache: "no-store",
  });
  if (response.status === 401 && retry && !["/auth/login", "/auth/refresh", "/auth/logout"].some((authPath) => path.startsWith(authPath))
    && !path.startsWith("/auth/setup/") && !path.includes("/register")) {
    if (await refreshSession(product)) return request(path, init, false, product);
  }
  return response;
}

export function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return request(path, init);
}

/** Constructive remains authenticated and product-scoped; there is no demo fallback. */
export function strictApiFetch(path: string, init?: RequestInit): Promise<Response> {
  return request(path, init);
}

export function constructiveApiFetch(path: string, init?: RequestInit): Promise<Response> {
  return request(path, init, true, "constructive");
}
