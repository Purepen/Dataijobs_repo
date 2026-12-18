import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/site";

export const dynamic = "force-dynamic";

// PLAN 11.4. Filtered list URLs are crawlable but endless; landing pages carry the canonical versions.
export default function robots(): MetadataRoute.Robots {
  const site = siteUrl();
  if (process.env.NOINDEX === "1") {
    // temporary deployments (e.g. a one-day Fly trial): keep every crawler out, list no sitemap
    return { rules: { userAgent: "*", disallow: "/" } };
  }
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/*?*cursor="] },
    ...(site ? { sitemap: `${site}/sitemap.xml` } : {}),
  };
}
