import { getLandings, getSitemapJobs } from "@/lib/api";
import { jobPath } from "@/lib/format";
import { allLandings } from "@/lib/landing";
import { SITEMAP_SIZE, STATIC_PAGES, noSiteUrl, siteUrl, urlset, xml } from "@/lib/site";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, { params }: { params: Promise<{ name: string }> }) {
  const site = siteUrl();
  if (!site) return noSiteUrl();
  const { name } = await params;
  if (name === "pages.xml") {
    const landings = allLandings(await getLandings());
    return xml(urlset([...STATIC_PAGES, ...landings.map((l) => l.path)].map((p) => ({ loc: site + p }))));
  }
  const m = /^jobs-(\d+)\.xml$/.exec(name);
  if (!m) return new Response("Not found\n", { status: 404 });
  const page = await getSitemapJobs(Number(m[1]), SITEMAP_SIZE);
  if (page.jobs.length === 0) return new Response("Not found\n", { status: 404 });
  return xml(urlset(page.jobs.map((j) => ({ loc: site + jobPath(j.id, j.title), lastmod: j.lastmod }))));
}
