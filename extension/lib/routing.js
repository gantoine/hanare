import { loadWorkspaces } from "./store.js";

export function normalizeSite(text) {
  const trimmed = text.trim();
  if (!trimmed) {
    return null;
  }
  try {
    const { protocol, hostname, pathname } = new URL(
      trimmed.includes("://") ? trimmed : `https://${trimmed}`,
    );
    const isSite = hostname.includes(".") || hostname === "localhost";
    if (!protocol.startsWith("http") || !isSite) {
      return null;
    }
    return hostname.replace(/^www\./, "") + pathname.replace(/\/+$/, "");
  } catch {
    return null;
  }
}

function matches(site, { hostname, pathname }) {
  const [host, ...segments] = site.split("/");
  const path = segments.length ? `/${segments.join("/")}` : "";
  return (
    (hostname === host || hostname.endsWith(`.${host}`)) &&
    (!path || pathname === path || pathname.startsWith(`${path}/`))
  );
}

export async function findRoute(url) {
  if (!url.startsWith("http")) {
    return null;
  }
  const target = new URL(url);
  const candidates = (await loadWorkspaces()).flatMap(({ id, sites = [] }) =>
    sites.filter((site) => matches(site, target)).map((site) => ({ id, site })),
  );
  candidates.sort((a, b) => b.site.length - a.site.length);
  return candidates[0]?.id ?? null;
}
