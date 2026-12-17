import type { Metadata } from "next";
import { JobBrowser } from "@/components/JobBrowser";
import type { SearchParams } from "@/lib/filters";

export const metadata: Metadata = { title: "Remote data and AI jobs",
  description: "Remote data and AI jobs from company career pages, newest first." };

export default async function Remote({ searchParams }: { searchParams: Promise<SearchParams> }) {
  return (
    <JobBrowser path="/remote" searchParams={await searchParams} base={{ remote: "remote" }} fixed={["remote"]}
                title="Remote data and AI jobs" listTitle="Remote jobs"
                lede="Jobs the company lists as remote. Many still hire only in certain countries; the location says where." />
  );
}
