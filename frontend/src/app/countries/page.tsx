// Rendered per request (data cached 5 min by fetch): a Docker build has no API to prerender from (12.1).
export const dynamic = "force-dynamic";

import type { Metadata } from "next";
import Link from "next/link";
import { getFacets } from "@/lib/api";
import { countryName } from "@/lib/format";

export const metadata: Metadata = { title: "Data and AI jobs by country",
  description: "Browse open data and AI jobs by country, with the number of open jobs in each." };

export default async function Countries() {
  const facets = await getFacets();
  const list = facets.country.map((c) => ({ code: c.key, name: countryName(c.key), count: c.count }))
    .sort((a, b) => a.name.localeCompare(b.name));
  const top = [...list].sort((a, b) => b.count - a.count).slice(0, 8);
  return (
    <div className="wrap">
      <section className="pagehead"><h1>Data and AI jobs by country</h1>
        <p className="lede">{list.length} countries have open jobs right now. Jobs with no stated country are under “Remote” or “Latest jobs”.</p>
      </section>
      <h2 className="section-title">Most jobs</h2>
      <ul className="tiles">
        {top.map((c) => (
          <li key={c.code}>
            <Link className="tile fam-an" href={`/?country=${c.code.toLowerCase()}`}>
              <div className="tile-head num">{c.count.toLocaleString("en")}</div>
              <div className="tile-body"><h3>{c.name}</h3><p>Open data and AI jobs</p></div>
            </Link>
          </li>
        ))}
      </ul>
      <h2 className="section-title">All countries, A to Z</h2>
      <ul className="columns">
        {list.map((c) => (
          <li key={c.code}>
            <Link href={`/?country=${c.code.toLowerCase()}`}>{c.name}<span className="count">{c.count}</span></Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
