import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/site";

export const dynamic = "force-dynamic";

// PLAN 11.4. Filtered list URLs are crawlable but endless; landing pages carry the canonical versions.
export default function robots(): MetadataRoute.Robots {
  const site = siteUrl();
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/*?*cursor="] },
    ...(site ? { sitemap: `${site}/sitemap.xml` } : {}),
  };
}
