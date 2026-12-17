// SEO landing pages (PLAN 11.3): /<role>-jobs, /<role>-jobs/<region|country>, /remote-<role>-jobs.
// A page exists only when the API reports at least one active job for it; anything else is a 404, never a thin page.
import type { Landings } from "@/lib/api";
import { countryName, slugify } from "@/lib/format";
import { REGIONS, ROLES, byKey, bySlug, type Term } from "@/lib/taxonomy";

export type Landing = {
  path: string;
  role: Term;
  remote?: boolean;
  region?: Term;
  country?: string;        // ISO alpha-2, upper case
  jobs: number;
};

export const countrySlug = (code: string) => slugify(countryName(code));

/** "/data-engineer-jobs" -> role; "/remote-data-engineer-jobs" -> role + remote. */
export function parseLandingSegment(segment: string): { role: Term; remote: boolean } | null {
  const m = /^(remote-)?(.+)-jobs$/.exec(segment);
  if (!m) return null;
  const role = bySlug(ROLES, m[2]);
  return role ? { role, remote: !!m[1] } : null;
}

/** Second segment: a region slug, else a country-name slug ("germany", "united-states"). */
export function parsePlace(segment: string, countries: string[]): { region?: Term; country?: string } | null {
  const region = bySlug(REGIONS, segment);
  if (region) return { region };
  const country = countries.find((c) => countrySlug(c) === segment);
  return country ? { country } : null;
}

export function rolePath(roleSlug: string) { return `/${roleSlug}-jobs`; }

/** Every landing page that has jobs, for the sitemap and the route check. */
export function allLandings(l: Landings): Landing[] {
  const out: Landing[] = [];
  for (const r of l.role) {
    const role = byKey(ROLES, r.role);
    if (role) out.push({ path: rolePath(role.slug), role, jobs: r.jobs });
  }
  for (const r of l.remote_role) {
    const role = byKey(ROLES, r.role);
    if (role) out.push({ path: `/remote-${role.slug}-jobs`, role, remote: true, jobs: r.jobs });
  }
  for (const r of l.role_region) {
    const role = byKey(ROLES, r.role), region = byKey(REGIONS, r.region);
    if (role && region) out.push({ path: `${rolePath(role.slug)}/${region.slug}`, role, region, jobs: r.jobs });
  }
  const regionSlugs = new Set(REGIONS.map((x) => x.slug));
  for (const r of l.role_country) {
    const role = byKey(ROLES, r.role);
    const slug = countrySlug(r.country);
    if (role && !regionSlugs.has(slug))                // "india" is the region page; the country would duplicate it
      out.push({ path: `${rolePath(role.slug)}/${slug}`, role, country: r.country, jobs: r.jobs });
  }
  return out;
}

export function landingTitle(l: Omit<Landing, "path" | "jobs">): string {
  const where = l.region ? (l.region.key === "remote_worldwide" ? " (remote, worldwide)" : ` in ${l.region.label}`)
    : l.country ? ` in ${countryName(l.country)}` : "";
  return `${l.remote ? "Remote " : ""}${l.role.label} jobs${where}`;
}
