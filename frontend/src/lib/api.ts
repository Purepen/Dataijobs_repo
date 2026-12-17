// Server-side client for the Dataijob API (PLAN 9.1). Runs only on the server: API_URL never reaches the browser.
import "server-only";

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
  summary: string | null;
  logo_id: number | null;
};

export type JobDetail = JobSummary & {
  description: string | null;
  apply_url: string;
  source_url: string;
  status: "active" | "expired" | "duplicate";
  expired_at: string | null;
  dup_of: number | null;
  attribution: { text: string; follow: boolean } | null;
};

export type JobPage = { jobs: JobSummary[]; total: number; next_cursor: string | null };
export type Meta = { last_run_finished_at: string | null; last_run_id: number | null; active_jobs: number };
export type FacetTerm = { key: string; slug?: string; label?: string; count: number };
export type Facets = { role: FacetTerm[]; seniority: FacetTerm[]; region: FacetTerm[]; remote: FacetTerm[];
                       country: FacetTerm[] };
export type Company = { name: string; jobs: number };

// 10.4: data is cached for at most 5 minutes, so each pipeline run shows up without a deploy.
export const REVALIDATE_SECONDS = 300;

export class ApiError extends Error {
  constructor(public status: number, path: string) {
    super(`API ${path} answered ${status}`);
  }
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { next: { revalidate: REVALIDATE_SECONDS } });
  if (!res.ok) throw new ApiError(res.status, path);
  return res.json() as Promise<T>;
}

export function listJobs(params: Record<string, string | undefined>): Promise<JobPage> {
  const qs = new URLSearchParams(Object.entries(params).filter((e): e is [string, string] => !!e[1])).toString();
  return get<JobPage>(`/jobs${qs ? `?${qs}` : ""}`);
}

export async function getJob(id: number): Promise<JobDetail | null> {
  try {
    return await get<JobDetail>(`/jobs/${id}`);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

export const getMeta = () => get<Meta>("/meta");
export const getFacets = () => get<Facets>("/facets");
export const getCompanies = () => get<{ companies: Company[] }>("/companies").then((r) => r.companies);

export type Landings = {
  role: { role: string; jobs: number }[];
  role_region: { role: string; region: string; jobs: number }[];
  role_country: { role: string; country: string; jobs: number }[];
  remote_role: { role: string; jobs: number }[];
};
export const getLandings = () => get<Landings>("/landings");

export type SitemapJobs = { total: number; jobs: { id: number; title: string; lastmod: string | null }[] };
export const getSitemapJobs = (page: number, size: number) => get<SitemapJobs>(`/sitemap-jobs?page=${page}&size=${size}`);
