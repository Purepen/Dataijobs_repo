// Server-side client for the Dataijob API (PLAN 9.1). Runs only on the server: API_URL never reaches the browser.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export type Salary = { min: number | null; max: number | null; currency: string | null; period: string | null };

export type JobSummary = {
  id: number;
  title: string;
  company: string;
  location: string | null;
  countries: string[];
  regions: string[];
  remote_type: "remote" | "hybrid" | "onsite" | "unknown";
  role: string | null;
  seniority: string | null;
  salary: Salary | null;
  listed_at: string | null;
  posted_at: string | null;
  first_seen: string;
  content_policy: "full" | "snippet";
};

export type JobPage = { jobs: JobSummary[]; next_cursor: string | null };

export type Meta = { last_run_finished_at: string | null; last_run_id: number | null; active_jobs: number };

// 10.4: every page revalidates at most every 5 minutes, so a pipeline run shows up without a deploy.
export const REVALIDATE_SECONDS = 300;

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { next: { revalidate: REVALIDATE_SECONDS } });
  if (!res.ok) throw new Error(`API ${path} answered ${res.status}`);
  return res.json() as Promise<T>;
}

export function listJobs(params: Record<string, string> = {}): Promise<JobPage> {
  const qs = new URLSearchParams(params).toString();
  return get<JobPage>(`/jobs${qs ? `?${qs}` : ""}`);
}

export function getMeta(): Promise<Meta> {
  return get<Meta>("/meta");
}
