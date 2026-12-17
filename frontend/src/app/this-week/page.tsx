import type { Metadata } from "next";
import { JobBrowser } from "@/components/JobBrowser";
import type { SearchParams } from "@/lib/filters";
import { sinceHours } from "@/lib/since";

export const metadata: Metadata = { title: "Data and AI jobs listed this week",
  description: "Data and AI jobs listed in the last 7 days, newest first." };

export default async function ThisWeek({ searchParams }: { searchParams: Promise<SearchParams> }) {
  return (
    <JobBrowser path="/this-week" searchParams={await searchParams} base={{ since: sinceHours(24 * 7) }}
                title="Jobs listed this week" listTitle="Listed in the last 7 days"
                lede="Every data and AI job that appeared in the last seven days." />
  );
}
