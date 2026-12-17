// Rendered per request (data cached 5 min by fetch): a Docker build has no API to prerender from (12.1).
export const dynamic = "force-dynamic";

import type { Metadata } from "next";
import Link from "next/link";
import { getCompanies } from "@/lib/api";

export const metadata: Metadata = { title: "Companies hiring in data and AI",
  description: "Every company with an open data or AI job on Dataijob, A to Z, with the number of open jobs." };

const letterOf = (name: string) => {
  const c = name.trim()[0]?.toUpperCase() ?? "#";
  return /[A-Z]/.test(c) ? c : "#";
};

export default async function Companies() {
  const companies = await getCompanies();
  const groups = new Map<string, typeof companies>();
  for (const c of companies) {
    const l = letterOf(c.name);
    groups.set(l, [...(groups.get(l) ?? []), c]);
  }
  const letters = [...groups.keys()].sort((a, b) => (a === "#" ? -1 : b === "#" ? 1 : a.localeCompare(b)));
  return (
    <div className="wrap">
      <section className="pagehead"><h1>Companies hiring in data and AI</h1>
        <p className="lede">{companies.length.toLocaleString("en")} companies have open data and AI jobs right now.</p>
      </section>
      <nav aria-label="Jump to letter"><ul className="az">
        {letters.map((l) => <li key={l}><a href={`#letter-${l === "#" ? "0" : l}`}>{l}</a></li>)}
      </ul></nav>
      {letters.map((l) => (
        <section key={l} id={`letter-${l === "#" ? "0" : l}`} className="letter" aria-label={`Companies starting with ${l}`}>
          <h2 className="section-title">{l}</h2>
          <ul className="columns">
            {groups.get(l)!.map((c) => (
              <li key={c.name}>
                <Link href={`/?company=${encodeURIComponent(c.name)}`}>{c.name}<span className="count">{c.jobs}</span></Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
