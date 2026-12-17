// D17: the site's public address. Empty until a domain exists, and there is NO default: a realistic placeholder would
// go live in sitemaps and markup. Code that needs an absolute URL refuses to run without it.
export function siteUrl(): string | null {
  const v = process.env.SITE_URL?.trim().replace(/\/+$/, "");
  return v ? v : null;
}

export const SITEMAP_SIZE = 50_000;            // sitemaps.org limit per file

// Pages that are always in the sitemap (landing pages and jobs are added from the API).
export const STATIC_PAGES = ["/", "/today", "/this-week", "/remote", "/roles", "/regions", "/countries", "/companies", "/about"];

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export function urlset(entries: { loc: string; lastmod?: string | null }[]): string {
  const body = entries.map((e) => `<url><loc>${esc(e.loc)}</loc>${e.lastmod ? `<lastmod>${e.lastmod}</lastmod>` : ""}</url>`);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${body.join("\n")}\n</urlset>\n`;
}

export function sitemapIndex(locs: string[]): string {
  const body = locs.map((l) => `<sitemap><loc>${esc(l)}</loc></sitemap>`);
  return `<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${body.join("\n")}\n</sitemapindex>\n`;
}

export const xml = (body: string) => new Response(body, { headers: { "content-type": "application/xml; charset=utf-8" } });
export const noSiteUrl = () => new Response("SITE_URL is not set: no sitemap until the site has a domain (D17).\n",
  { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
