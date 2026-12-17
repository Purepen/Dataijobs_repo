import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { JobBrowser } from "@/components/JobBrowser";
import { listJobs } from "@/lib/api";
import type { SearchParams } from "@/lib/filters";
import { plural } from "@/lib/format";
import { landingTitle, parseLandingSegment } from "@/lib/landing";

type Props = { params: Promise<{ landing: string }>; searchParams: Promise<SearchParams> };

async function resolve(segment: string) {
  const p = parseLandingSegment(segment);
  if (!p) return null;
  const base = { role: p.role.key, remote: p.remote ? "remote" : undefined };
  const total = (await listJobs({ ...base, limit: "1" })).total;
  return total > 0 ? { ...p, base, total } : null;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const r = await resolve((await params).landing);
  if (!r) return { title: "Page not found" };
  const title = landingTitle(r);
  return {
    title,
    description: `${plural(r.total, `open ${r.remote ? "remote " : ""}${r.role.label} job`)} from company career pages, newest first. Updated every few hours.`,
    alternates: { canonical: `/${(await params).landing}` },
  };
}

export default async function RoleLanding({ params, searchParams }: Props) {
  const { landing } = await params;
  const r = await resolve(landing);
  if (!r) notFound();
  const fixed = r.remote ? (["role", "remote"] as const) : (["role"] as const);
  return (
    <JobBrowser path={`/${landing}`} searchParams={await searchParams} base={r.base} fixed={[...fixed]}
                title={landingTitle(r)} listTitle={`${r.remote ? "Remote " : ""}${r.role.label} jobs`}
                lede={`Every open ${r.remote ? "remote " : ""}${r.role.label} job we track, newest first, straight from company career pages.`} />
  );
}
