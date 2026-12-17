import Link from "next/link";
import type { Facets } from "@/lib/api";
import { REGIONS, ROLES, familyOf } from "@/lib/taxonomy";

// Side column on list pages: browse by role and region, with live counts.
export function BrowseAside({ facets, currentRole, currentRegion }:
  { facets: Facets; currentRole?: string; currentRegion?: string }) {
  const roleCount = Object.fromEntries(facets.role.map((r) => [r.key, r.count]));
  const regionCount = Object.fromEntries(facets.region.map((r) => [r.key, r.count]));
  return (
    <aside aria-label="Browse">
      <div className="panel">
        <h2>Browse by role</h2>
        <ul className="links">
          {ROLES.map((r) => (
            <li key={r.key}>
              <Link href={`/?role=${r.slug}`} className={`fam-${familyOf(r.key)}`}
                    aria-current={currentRole === r.slug ? "page" : undefined}>
                <span className="dot" aria-hidden="true" />{r.label}<span className="count">{roleCount[r.key] ?? 0}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
      <div className="panel">
        <h2>Browse by region</h2>
        <ul className="links">
          {REGIONS.filter((r) => regionCount[r.key]).map((r) => (
            <li key={r.key}>
              <Link href={`/?region=${r.slug}`} className="fam-en"
                    aria-current={currentRegion === r.slug ? "page" : undefined}>
                <span className="dot" aria-hidden="true" />{r.label}<span className="count">{regionCount[r.key]}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
