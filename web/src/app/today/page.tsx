import type { Metadata } from "next";
import { JobBrowser } from "@/components/JobBrowser";
import type { SearchParams } from "@/lib/filters";
import { sinceHours } from "@/lib/since";

export const metadata: Metadata = { title: "Data and AI jobs listed today",
  description: "Data and AI jobs listed in the last 24 hours, newest first." };

export default async function Today({ searchParams }: { searchParams: Promise<SearchParams> }) {
  return (
    <JobBrowser path="/today" searchParams={await searchParams} base={{ since: sinceHours(24) }}
                title="Jobs listed today" listTitle="Listed in the last 24 hours"
                lede="Every data and AI job that appeared in the last 24 hours." />
  );
}
