// PLAN 11.4 check: count every <loc> in the sitemap index and its shards. Compare with the SQL count printed separately.
// Run against a server started with SITE_URL set. Run: node scripts/check-sitemap.mjs
const SITE = process.env.SITE ?? "http://localhost:3000";
const idx = await fetch(`${SITE}/sitemap.xml`);
if (!idx.ok) { console.log(`sitemap.xml -> ${idx.status}: ${await idx.text()}`); process.exit(1); }
const locs = (x) => [...x.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
const shards = locs(await idx.text());
let total = 0, jobs = 0, pages = 0;
const seen = new Set();
for (const s of shards) {
  const res = await fetch(s.replace(/^https?:\/\/[^/]+/, SITE));
  const urls = locs(await res.text());
  if (!res.ok || urls.length > 50000) { console.log(`FAIL shard ${s}: ${res.status}, ${urls.length} urls`); process.exit(1); }
  for (const u of urls) seen.add(u);
  total += urls.length;
  if (s.includes("/jobs-")) jobs += urls.length; else pages += urls.length;
}
console.log(`shards ${shards.length}; urls ${total} (jobs ${jobs}, pages ${pages}); unique ${seen.size}`);
process.exit(seen.size === total ? 0 : 1);
