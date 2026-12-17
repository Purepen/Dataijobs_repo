// PLAN 10.3 check: WCAG 2.2 contrast for every text/background token pair, light and dark, read from globals.css.
// Exits 1 if a body-text pair is under 4.5:1 or a large-text / UI pair is under 3:1.
// Run: node scripts/contrast.mjs
import fs from "node:fs";

const css = fs.readFileSync(new URL("../src/app/globals.css", import.meta.url), "utf8");
const block = (re) => {
  const m = css.match(re);
  if (!m) throw new Error(`token block not found: ${re}`);
  return Object.fromEntries([...m[1].matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\b/g)].map((x) => [x[1], x[2]]));
};
const light = block(/:root\s*\{([\s\S]*?)\n\}/);
const dark = { ...light, ...block(/@media \(prefers-color-scheme: dark\)\s*\{\s*:root\s*\{([\s\S]*?)\n  \}/) };

const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// [foreground, background, kind, where]  kind: body (4.5) | ui (3, UI parts, focus rings, large text)
const PAIRS = [
  ["text", "bg", "body", "page text"], ["text", "surface", "body", "card text"],
  ["text-muted", "bg", "body", "ledes, counts"], ["text-muted", "surface", "body", "summaries, facts"],
  ["accent", "bg", "body", "fresh-ink dates"], ["accent", "surface", "body", "fresh-ink dates on cards"],
  ["accent-ink", "accent", "body", "button label"], ["danger", "surface", "body", "closed-job heading"],
  ["danger", "bg", "body", "errors"], ["band-text", "band", "body", "header, tabs, footer"],
  ["band-text", "band-hover", "body", "hovered tab"], ["text", "bg", "body", "current tab"],
  ...["an", "en", "sc", "ml", "pr"].flatMap((f) => [
    [f, `${f}-tint`, "body", `${f} badge and role tag`],
    [f, "surface", "ui", `${f} browse dot`],
  ]),
  ["line-strong", "surface", "ui", "field and button borders"], ["line-strong", "bg", "ui", "fields on the page"],
  ["accent", "surface", "ui", "focus ring on cards"], ["accent", "bg", "ui", "focus ring on the page"],
  ["band-text", "band", "ui", "focus ring on the band"],
];
const WORDMARK = { light: ["en-tint", "band"], dark: ["accent", "band"] };   // the "job" in the wordmark

let failed = 0;
for (const [name, t] of [["light", light], ["dark", dark]]) {
  console.log(`\n${name}`);
  for (const [fg, bg, kind, where] of [...PAIRS, [...WORDMARK[name], "body", "wordmark accent"]]) {
    const r = ratio(t[fg], t[bg]);
    const min = kind === "body" ? 4.5 : 3;
    const ok = r >= min;
    if (!ok) failed++;
    console.log(`  ${ok ? "pass" : "FAIL"}  ${r.toFixed(2).padStart(5)}:1  (min ${min})  --${fg} ${t[fg]} on --${bg} ${t[bg]}  ${where}`);
  }
}
console.log(failed ? `\n${failed} pair(s) below WCAG AA` : "\nall pairs meet WCAG 2.2 AA");
process.exit(failed ? 1 : 0);
