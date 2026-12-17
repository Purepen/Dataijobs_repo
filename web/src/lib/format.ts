import type { Salary } from "@/lib/api";

const PERIOD: Record<string, string> = { year: "a year", month: "a month", week: "a week", day: "a day", hour: "an hour" };

// D9: only structured salary fields; shown as the source states them, never converted.
export function formatSalary(s: Salary | null): string | null {
  if (!s || (s.min == null && s.max == null)) return null;
  const fmt = (n: number) => {
    if (!s.currency) return new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(n);
    try {
      return new Intl.NumberFormat("en", { style: "currency", currency: s.currency, notation: "compact",
                                           maximumFractionDigits: n >= 1000 ? 0 : 2 }).format(n);
    } catch {
      return `${s.currency} ${n}`;
    }
  };
  const range = s.min != null && s.max != null && s.min !== s.max ? `${fmt(s.min)}–${fmt(s.max)}` : fmt((s.max ?? s.min)!);
  return s.period ? `${range} ${PERIOD[s.period] ?? `per ${s.period}`}` : range;
}

const DAY = 86_400_000;

// "Today", "Yesterday", "3 days ago", then "12 Dec". Dates are UTC from the API.
export function formatListed(iso: string | null, now = Date.now()): string {
  if (!iso) return "Date not given";
  const t = Date.parse(iso);
  const hours = (now - t) / 3_600_000;
  if (hours < 1) return "Within the hour";
  if (hours < 24) return `${Math.floor(hours)} ${Math.floor(hours) === 1 ? "hour" : "hours"} ago`;
  const days = Math.floor((now - t) / DAY);
  if (days < 2) return "Yesterday";
  if (days < 7) return `${days} days ago`;
  return new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

export function formatDate(iso: string | null): string | null {
  return iso ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }) : null;
}

const regionNames = new Intl.DisplayNames(["en"], { type: "region" });
export function countryName(code: string): string {
  try {
    return regionNames.of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

export function initials(name: string): string {
  const words = name.replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean);
  const letters = (words.length > 1 ? [words[0], words[1]] : [words[0] ?? "?"]).map((w) => w[0]);
  return letters.join("").toUpperCase();
}

export function slugify(text: string): string {
  return text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80) || "job";
}

export const jobPath = (id: number, title: string) => `/jobs/${id}-${slugify(title)}`;

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
