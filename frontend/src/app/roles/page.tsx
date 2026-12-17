// Rendered per request (data cached 5 min by fetch): a Docker build has no API to prerender from (12.1).
export const dynamic = "force-dynamic";

import type { Metadata } from "next";
import Link from "next/link";
import { getFacets } from "@/lib/api";
import { plural } from "@/lib/format";
import { FAMILY_BLURB, ROLES, SENIORITY, familyOf } from "@/lib/taxonomy";

export const metadata: Metadata = { title: "Data and AI jobs by role",
  description: "Browse open data and AI jobs by role: analysts, engineers, scientists, ML and AI, product and leadership." };

export default async function Roles() {
  const facets = await getFacets();
  const roleCount = Object.fromEntries(facets.role.map((r) => [r.key, r.count]));
  const senCount = Object.fromEntries(facets.seniority.map((r) => [r.key, r.count]));
  return (
    <div className="wrap">
      <section className="pagehead"><h1>Data and AI jobs by role</h1>
        <p className="lede">Pick a role to see its open jobs, newest first. Every page has its own link to bookmark or share.</p>
      </section>
      <ul className="tiles">
        {ROLES.map((r) => {
          const fam = familyOf(r.key);
          return (
            <li key={r.key}>
              <Link className={`tile fam-${fam}`} href={`/${r.slug}-jobs`}>
                <div className="tile-head num">{(roleCount[r.key] ?? 0).toLocaleString("en")}</div>
                <div className="tile-body"><h3>{r.label} jobs</h3><p>{FAMILY_BLURB[fam]}</p></div>
              </Link>
            </li>
          );
        })}
      </ul>
      <h2 className="section-title">By seniority</h2>
      <ul className="tiles">
        {SENIORITY.map((s) => (
          <li key={s.key}>
            <Link className="tile fam-en" href={`/?seniority=${s.slug}`}>
              <div className="tile-head num">{(senCount[s.key] ?? 0).toLocaleString("en")}</div>
              <div className="tile-body"><h3>{s.label}</h3><p>{plural(senCount[s.key] ?? 0, "open job")}</p></div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
