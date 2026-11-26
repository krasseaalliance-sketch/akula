export const APP_BASE_PATH = process.env.NEXT_PUBLIC_APP_BASE_PATH ?? "/scout";
export const SCOUT_BASE_PATH = APP_BASE_PATH;
export const CORE_ROUTE = "/core";

export function appPath(path: string): string {
  if (path === "/") return APP_BASE_PATH;
  return `${APP_BASE_PATH}${path.startsWith("/") ? path : `/${path}`}`;
}

export function constructivePath(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "core") {
    return normalized === "/" ? "/constructive" : `/constructive${normalized}`;
  }
  return appPath(normalized);
}

export const scoutPath = appPath;
export const corePath = () => appPath(CORE_ROUTE);
