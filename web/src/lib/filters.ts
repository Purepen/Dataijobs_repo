// URL-driven filters (PLAN 10.5): every filter state is a URL that can be shared and crawled.
// URLs carry readable slugs (?role=data-engineer&region=uk-europe); the API gets taxonomy keys.
import { REGIONS, ROLES, SENIORITY, WORK_MODES, bySlug, type Term } from "@/lib/taxonomy";
import { countryName } from "@/lib/format";

export type SearchParams = Record<string, string | string[] | undefined>;

export type Filters = {
  q?: string;
  role?: string;       // slugs
  seniority?: string;
  region?: string;
  country?: string;    // ISO alpha-2, lower case in the URL
  remote?: string;
  pay?: string;        // "1" = only jobs that state pay
  company?: string;
};

export const FILTER_KEYS = ["q", "role", "seniority", "region", "country", "remote", "pay", "company"] as const;

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v)?.trim() || undefined;

/** Reads the URL; unknown values are dropped, so a stale link never errors. */
export function readFilters(sp: SearchParams): Filters {
  const f: Filters = {};
  const q = one(sp.q);
  if (q) f.q = q.slice(0, 120);
  const pick = (name: keyof Filters, terms: Term[]) => {
    const v = one(sp[name]);
    if (v && bySlug(terms, v)) f[name] = v;
  };
  pick("role", ROLES);
  pick("seniority", SENIORITY);
  pick("region", REGIONS);
  pick("remote", WORK_MODES);
  const c = one(sp.country);
  if (c && /^[a-z]{2}$/i.test(c)) f.country = c.toLowerCase();
  if (one(sp.pay) === "1") f.pay = "1";
  const co = one(sp.company);
  if (co) f.company = co.slice(0, 120);
  return f;
}

/** API parameters for the filters (keys, not slugs). */
export function apiParams(f: Filters): Record<string, string | undefined> {
  return {
    q: f.q,
    role: bySlug(ROLES, f.role)?.key,
    seniority: bySlug(SENIORITY, f.seniority)?.key,
    region: bySlug(REGIONS, f.region)?.key,
    remote: bySlug(WORK_MODES, f.remote)?.key,
    country: f.country?.toUpperCase(),
    has_salary: f.pay ? "true" : undefined,
    company: f.company,
  };
}

export function hrefWith(path: string, f: Filters, extra: Record<string, string | undefined> = {}): string {
  const qs = new URLSearchParams();
  for (const k of FILTER_KEYS) if (f[k]) qs.set(k, f[k]!);
  for (const [k, v] of Object.entries(extra)) if (v) qs.set(k, v);
  const s = qs.toString();
  return s ? `${path}?${s}` : path;
}

export function activeCount(f: Filters): number {
  return FILTER_KEYS.filter((k) => f[k]).length;
}

/** Human labels for the active filters, each with the URL that removes just that filter (empty state, 10.5). */
export function describe(path: string, f: Filters): { label: string; removeHref: string }[] {
  const out: { label: string; removeHref: string }[] = [];
  const without = (k: keyof Filters) => hrefWith(path, { ...f, [k]: undefined });
  if (f.q) out.push({ label: `“${f.q}”`, removeHref: without("q") });
  if (f.role) out.push({ label: bySlug(ROLES, f.role)!.label, removeHref: without("role") });
  if (f.seniority) out.push({ label: bySlug(SENIORITY, f.seniority)!.label, removeHref: without("seniority") });
  if (f.region) out.push({ label: bySlug(REGIONS, f.region)!.label, removeHref: without("region") });
  if (f.country) out.push({ label: countryName(f.country), removeHref: without("country") });
  if (f.remote) out.push({ label: bySlug(WORK_MODES, f.remote)!.label, removeHref: without("remote") });
  if (f.pay) out.push({ label: "States pay", removeHref: without("pay") });
  if (f.company) out.push({ label: f.company, removeHref: without("company") });
  return out;
}
