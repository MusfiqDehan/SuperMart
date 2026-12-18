export type HostClassification =
  | { kind: "apex"; host: string }
  | { kind: "tenant"; host: string; subdomain: string | null; isCustomDomain: boolean };

let cachedApexRaw: string | undefined;
let cachedApexList: string[] = [];

function parseApexDomains(): string[] {
  const raw =
    process.env.NEXT_PUBLIC_APEX_DOMAINS ||
    "localhost,127.0.0.1,supermart.musfiqdehan.com";
  if (raw === cachedApexRaw) {
    return cachedApexList;
  }
  cachedApexRaw = raw;
  cachedApexList = raw
    .split(",")
    .map((h) => h.trim().toLowerCase())
    .filter(Boolean);
  return cachedApexList;
}

let cachedRootRaw: string | undefined;
let cachedRootVal = "localhost";

export function getRootDomain(): string {
  const raw = process.env.NEXT_PUBLIC_ROOT_DOMAIN || "localhost";
  if (raw === cachedRootRaw) {
    return cachedRootVal;
  }
  cachedRootRaw = raw;
  cachedRootVal = raw.trim().toLowerCase() || "localhost";
  return cachedRootVal;
}

export function stripPort(hostHeader: string | null | undefined): string {
  if (!hostHeader) return "";
  return hostHeader.split(":")[0]?.trim().toLowerCase() ?? "";
}

export function classifyHost(hostHeader: string | null | undefined): HostClassification {
  const host = stripPort(hostHeader);
  const apexDomains = parseApexDomains();

  if (!host || apexDomains.includes(host) || host === `www.${getRootDomain()}`) {
    return { kind: "apex", host: host || "localhost" };
  }

  for (const base of apexDomains) {
    if (base === "127.0.0.1") continue;
    const suffix = `.${base}`;
    if (host.endsWith(suffix) && host.length > suffix.length) {
      const sub = host.slice(0, -suffix.length);
      if (sub && !sub.includes(".")) {
        return { kind: "tenant", host, subdomain: sub, isCustomDomain: false };
      }
    }
  }

  return { kind: "tenant", host, subdomain: null, isCustomDomain: true };
}

export function buildTenantOrigin(domainOrSubdomain: string): string {
  const root = getRootDomain();
  const isLocal = root === "localhost" || root === "127.0.0.1";
  const scheme = isLocal ? "http" : "https";
  const port = isLocal ? ":3002" : "";
  const cleaned = domainOrSubdomain.trim().toLowerCase();
  const fullHost = cleaned.includes(".") ? cleaned : `${cleaned}.${root}`;
  return `${scheme}://${fullHost}${port}`;
}

export function buildApexOrigin(): string {
  const root = getRootDomain();
  const isLocal = root === "localhost" || root === "127.0.0.1";
  return isLocal ? `http://${root}:3002` : `https://${root}`;
}
