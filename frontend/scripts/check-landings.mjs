// PLAN 11.3 check: every generated landing page answers 200 with a unique <title> and >= 1 job card;
// empty combinations answer 404 (never a thin page). Needs the site (SITE=http://localhost:3000) and API_URL.
// Run: node scripts/check-landings.mjs
const SITE = process.env.SITE ?? "http://localhost:3000";
const API = process.env.API_URL ?? "http://127.0.0.1:8000";
const tax = JSON.parse(await (await import("node:fs")).promises.readFile(new URL("../src/taxonomy.json", import.meta.url), "utf8"));
const roleSlug = Object.fromEntries(tax.roles.map((r) => [r.key, r.slug]));
const regionSlug = Object.fromEntries(tax.regions.map((r) => [r.key, r.slug]));
const regionSlugs = new Set(Object.values(regionSlug));
const names = new Intl.DisplayNames(["en"], { type: "region" });
const slugify = (t) => t.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80);

const l = await (await fetch(`${API}/landings`)).json();
const routes = [
  ...l.role.map((r) => `/${roleSlug[r.role]}-jobs`),
  ...l.remote_role.map((r) => `/remote-${roleSlug[r.role]}-jobs`),
  ...l.role_region.map((r) => `/${roleSlug[r.role]}-jobs/${regionSlug[r.region]}`),
  ...l.role_country.map((r) => `/${roleSlug[r.role]}-jobs/${slugify(names.of(r.country))}`)
    .filter((p) => !regionSlugs.has(p.split("/")[2])),
];
const present = new Set(routes);
// Empty combinations: roles x regions that the API did not list.
const empties = [];
for (const role of Object.keys(roleSlug)) for (const reg of Object.keys(regionSlug)) {
  const p = `/${roleSlug[role]}-jobs/${regionSlug[reg]}`;
  if (!present.has(p)) empties.push(p);
}
empties.push("/not-a-role-jobs", "/data-engineer-jobs/atlantis");

const titles = new Map();
let bad = 0;
async function check(path) {
  const res = await fetch(SITE + path, { redirect: "manual" });
  const html = await res.text();
  const title = (html.match(/<title>([^<]*)<\/title>/) ?? [])[1];
  const cards = (html.match(/class="card fam-/g) ?? []).length;
  return { status: res.status, title, cards };
}
const queue = [...routes];
await Promise.all(Array.from({ length: 6 }, async () => {
  while (queue.length) {
    const p = queue.shift();
    const r = await check(p);
    if (r.status !== 200 || !r.title || r.cards < 1) { bad++; console.log(`FAIL ${p}: ${r.status}, cards ${r.cards}, title ${r.title}`); }
    if (r.title) titles.set(r.title, [...(titles.get(r.title) ?? []), p]);
  }
}));
const dupes = [...titles].filter(([, ps]) => ps.length > 1);
for (const [t, ps] of dupes) { bad++; console.log(`DUPLICATE TITLE "${t}": ${ps.join(", ")}`); }
let emptyBad = 0;
for (const p of empties) {
  const r = await check(p);
  if (r.status !== 404) { emptyBad++; console.log(`EMPTY NOT 404 ${p}: ${r.status}`); }
}
console.log(`landing routes: ${routes.length} (role ${l.role.length}, remote ${l.remote_role.length}, ` +
  `role x region ${l.role_region.length}, role x country ${routes.length - l.role.length - l.remote_role.length - l.role_region.length}); ` +
  `failures ${bad}; unique titles ${titles.size}; empty combinations checked ${empties.length}, not 404: ${emptyBad}`);
process.exit(bad || emptyBad ? 1 : 0);
