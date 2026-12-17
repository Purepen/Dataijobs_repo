import type { Metadata } from "next";
import { JobBrowser } from "@/components/JobBrowser";
import type { SearchParams } from "@/lib/filters";

export const metadata: Metadata = { title: { absolute: "Dataijob: data and AI jobs, newest first" } };

export default async function Home({ searchParams }: { searchParams: Promise<SearchParams> }) {
  return (
    <JobBrowser path="/" searchParams={await searchParams} title="Data and AI jobs, newest first"
                lede="Straight from company career pages worldwide. Closed jobs drop off on their own." />
  );
}
