import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { JobBrowser } from "@/components/JobBrowser";
import { getFacets, listJobs } from "@/lib/api";
import type { SearchParams } from "@/lib/filters";
import { plural } from "@/lib/format";
import { landingTitle, parseLandingSegment, parsePlace } from "@/lib/landing";

type Props = { params: Promise<{ landing: string; place: string }>; searchParams: Promise<SearchParams> };

async function resolve(segment: string, placeSeg: string) {
  const p = parseLandingSegment(segment);
  if (!p || p.remote) return null;                       // /remote-<role>-jobs has no place pages
  const facets = await getFacets();
  const place = parsePlace(placeSeg, facets.country.map((c) => c.key));
  if (!place) return null;
  const base = { role: p.role.key, region: place.region?.key, country: place.country };
  const total = (await listJobs({ ...base, limit: "1" })).total;
  return total > 0 ? { ...p, ...place, base, total } : null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { landing, place } = await params;
  const r = await resolve(landing, place);
  if (!r) return { title: "Page not found" };
  const title = landingTitle(r);
  return {
    title,
    description: `${plural(r.total, "open job")}: ${title}, from company career pages, newest first. Updated every few hours.`,
    alternates: { canonical: `/${landing}/${place}` },
  };
}

export default async function PlaceLanding({ params, searchParams }: Props) {
  const { landing, place } = await params;
  const r = await resolve(landing, place);
  if (!r) notFound();
  const title = landingTitle(r);
  return (
    <JobBrowser path={`/${landing}/${place}`} searchParams={await searchParams} base={r.base}
                fixed={["role", r.region ? "region" : "country"]}
                title={title} listTitle={title}
                lede={`${title}, newest first, straight from company career pages.`} />
  );
}
