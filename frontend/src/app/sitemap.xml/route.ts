// PLAN 11.4: sitemap index -> /sitemaps/pages.xml + /sitemaps/jobs-N.xml (each <= 50,000 URLs).
import { getSitemapJobs } from "@/lib/api";
import { SITEMAP_SIZE, noSiteUrl, siteUrl, sitemapIndex, xml } from "@/lib/site";

export const dynamic = "force-dynamic";

export async function GET() {
  const site = siteUrl();
  if (!site) return noSiteUrl();
  const { total } = await getSitemapJobs(1, 1);
  const shards = Math.max(1, Math.ceil(total / SITEMAP_SIZE));
  return xml(sitemapIndex([`${site}/sitemaps/pages.xml`,
    ...Array.from({ length: shards }, (_, i) => `${site}/sitemaps/jobs-${i + 1}.xml`)]));
}
