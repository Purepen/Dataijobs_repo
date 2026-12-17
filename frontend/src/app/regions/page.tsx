// Rendered per request (data cached 5 min by fetch): a Docker build has no API to prerender from (12.1).
export const dynamic = "force-dynamic";

import type { Metadata } from "next";
import Link from "next/link";
import { getFacets } from "@/lib/api";
import { REGIONS } from "@/lib/taxonomy";

export const metadata: Metadata = { title: "Data and AI jobs by region",
  description: "Browse open data and AI jobs by region: remote worldwide, US and Canada, UK and Europe, Africa, India, Asia-Pacific." };

const BLURB: Record<string, string> = {
  remote_worldwide: "Remote jobs open to people anywhere",
  us_ca: "United States and Canada",
  uk_eu: "United Kingdom and the rest of Europe",
  africa: "Jobs across the African continent",
  india: "Jobs based in India",
  apac: "Asia and the Pacific",
  other: "Latin America, the Middle East and more",
};

export default async function Regions() {
  const facets = await getFacets();
  const count = Object.fromEntries(facets.region.map((r) => [r.key, r.count]));
  return (
    <div className="wrap">
      <section className="pagehead"><h1>Data and AI jobs by region</h1>
        <p className="lede">A job listed in several places appears under each of its regions.</p>
      </section>
      <ul className="tiles">
        {REGIONS.map((r) => (
          <li key={r.key}>
            <Link className="tile fam-en" href={`/?region=${r.slug}`}>
              <div className="tile-head num">{(count[r.key] ?? 0).toLocaleString("en")}</div>
              <div className="tile-body"><h3>{r.label}</h3><p>{BLURB[r.key] ?? "Open data and AI jobs"}</p></div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
