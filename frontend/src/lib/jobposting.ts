// PLAN 11.2 / D11: schema.org JobPosting JSON-LD, mapped only from real columns.
// Rules from Google's JobPosting docs (developers.google.com/search/docs/appearance/structured-data/job-posting,
// read 2026-12-18): required datePosted, description (HTML), hiringOrganization, jobLocation with addressCountry,
// title; TELECOMMUTE only for 100 % remote jobs, with applicantLocationRequirements naming at least one country;
// validThrough omitted when the expiry is unknown; markup only on single-job pages, never on expired jobs; everything
// in the markup must be visible on the page.
// When a required value does not exist we return null (no markup) instead of inventing one.
import type { JobDetail } from "@/lib/api";
import { countryName } from "@/lib/format";

const UNIT: Record<string, string> = { hour: "HOUR", day: "DAY", week: "WEEK", month: "MONTH", year: "YEAR" };

export type JobPostingResult = { data: Record<string, unknown> } | { data: null; reason: string };

export function jobPosting(job: JobDetail): JobPostingResult {
  if (job.status !== "active") return { data: null, reason: "not active" };
  if (job.content_policy !== "full") return { data: null, reason: "snippet job (D11)" };
  if (!job.description) return { data: null, reason: "no description" };
  // datePosted must be the employer's date; first_seen would tell Google a date we do not know (11.2 Watch).
  if (!job.posted_at) return { data: null, reason: "no employer posting date" };
  if (job.countries.length === 0) return { data: null, reason: "no country" };

  const data: Record<string, unknown> = {
    "@context": "https://schema.org/",
    "@type": "JobPosting",
    title: job.title,
    description: job.description,
    datePosted: job.posted_at,
    hiringOrganization: { "@type": "Organization", name: job.company },
  };
  const places = job.countries.map((c) => ({
    "@type": "Place",
    address: { "@type": "PostalAddress", addressCountry: c },
  }));
  if (job.remote_type === "remote") {
    data.jobLocationType = "TELECOMMUTE";
    data.applicantLocationRequirements = job.countries.map((c) => ({ "@type": "Country", name: countryName(c) }));
  } else {
    data.jobLocation = places.length === 1 ? places[0] : places;
  }
  const s = job.salary;
  if (s && s.currency && s.period && UNIT[s.period] && (s.min != null || s.max != null)) {
    const value: Record<string, unknown> = { "@type": "QuantitativeValue", unitText: UNIT[s.period] };
    if (s.min != null && s.max != null && s.min !== s.max) { value.minValue = s.min; value.maxValue = s.max; }
    else value.value = s.max ?? s.min;
    data.baseSalary = { "@type": "MonetaryAmount", currency: s.currency, value };
  }
  return { data };
}

/** JSON for a <script> tag: "<" escaped so description HTML can never close the script element. */
export const toScriptJson = (d: unknown) => JSON.stringify(d).replace(/</g, "\\u003c");
