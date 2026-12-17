import type { Metadata } from "next";
import Link from "next/link";
import { notFound, permanentRedirect } from "next/navigation";
import { getJob, listJobs, type JobDetail } from "@/lib/api";
import { countryName, formatDate, formatListed, formatSalary, jobPath } from "@/lib/format";
import { ROLES, SENIORITY, WORK_MODES, byKey, familyOf } from "@/lib/taxonomy";
import { CompanyBadge } from "@/components/CompanyBadge";
import { Icon } from "@/components/Icon";
import { JobCard } from "@/components/JobCard";
import { jobPosting, toScriptJson } from "@/lib/jobposting";

type Params = { params: Promise<{ slug: string }> };

const idOf = (slug: string) => {
  const m = /^(\d+)(?:-|$)/.exec(slug);
  return m ? Number(m[1]) : null;
};

async function load(slug: string): Promise<JobDetail> {
  const id = idOf(slug);
  const job = id ? await getJob(id) : null;
  if (!job) notFound();
  if (job.status === "duplicate" && job.dup_of) permanentRedirect(`/jobs/${job.dup_of}`);
  const canonical = jobPath(job.id, job.title);
  if (`/jobs/${slug}` !== canonical) permanentRedirect(canonical);   // one URL per job
  return job;
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { slug } = await params;
  const id = idOf(slug);
  const job = id ? await getJob(id) : null;
  if (!job) return { title: "Job not found" };
  const where = job.location ? `, ${job.location}` : "";
  return {
    title: `${job.title} at ${job.company}${job.status === "expired" ? " (closed)" : ""}`,
    description: (job.summary ?? `${job.title} at ${job.company}${where}.`).slice(0, 160),
    alternates: { canonical: jobPath(job.id, job.title) },
    robots: job.status === "expired" ? { index: false } : undefined,
  };
}

function hostOf(url: string): string {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return "the source"; }
}

export default async function JobPage({ params }: Params) {
  const { slug } = await params;
  const job = await load(slug);
  const closed = job.status === "expired";
  const pay = formatSalary(job.salary);
  const role = byKey(ROLES, job.role);
  const level = byKey(SENIORITY, job.seniority);
  const mode = byKey(WORK_MODES, job.remote_type);
  const similar = closed && job.role
    ? (await listJobs({ role: job.role, limit: "4" })).jobs.filter((j) => j.id !== job.id).slice(0, 3)
    : [];
  // Aggregator terms (8.1): Remote OK asks for a followed link; everything else is nofollow.
  const rel = job.attribution?.follow ? "noopener" : "nofollow noopener";
  const now = Date.now();
  const ld = jobPosting(job);
  return (
    <div className="wrap">
      {ld.data && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: toScriptJson(ld.data) }} />}
      <div className="detail">
        <article className={`fam-${familyOf(job.role)}`}>
          <Link className="back" href="/"><Icon name="arrowLeft" />All jobs</Link>
          {closed && (
            <div className="closed" role="status" style={{ margin: "var(--s-4) 0" }}>
              <h2>This job has closed</h2>
              <p>It was removed from {job.company}’s careers page{job.expired_at ? ` around ${formatDate(job.expired_at)}` : ""}.
                {similar.length > 0 && " Similar open jobs are below."}</p>
            </div>
          )}
          <header className="detail-head" style={{ marginTop: "var(--s-4)" }}>
            <CompanyBadge company={job.company} logoId={job.logo_id} />
            <div>
              <h1>{job.title}</h1>
              <p className="company">at <b>{job.company}</b></p>
              <div className="facts">
                <span className="fact"><Icon name="calendar" /><time dateTime={job.listed_at ?? undefined}>{formatListed(job.listed_at, now)}</time></span>
                {job.location && <span className="fact"><Icon name="pin" />{job.location}</span>}
                {mode && <span className="mode">{mode.label}</span>}
                {role && <span className="tag">{role.label}</span>}
              </div>
            </div>
          </header>

          {job.content_policy === "full" && job.description ? (
            // Sanitised on ingest with an allow-list (PLAN 3.4, nh3): structure and links only.
            <div className="prose" dangerouslySetInnerHTML={{ __html: job.description }} />
          ) : (
            <div className="prose">
              {job.description && <p>{job.description}</p>}
              <p><a href={job.source_url} rel={rel} target="_blank">
                Read the full posting on {hostOf(job.source_url)}</a>{job.attribution ? ` (${job.attribution.text})` : ""}.</p>
            </div>
          )}

          {similar.length > 0 && (
            <section aria-labelledby="similar" style={{ marginTop: "var(--s-7)" }}>
              <h2 id="similar" className="section-title">Similar open jobs</h2>
              <ol className="cards">{similar.map((j) => <JobCard key={j.id} job={j} now={now} />)}</ol>
            </section>
          )}
        </article>

        <aside className="applybox" aria-label="Job summary">
          {!closed && (
            <a className="btn" href={job.apply_url} rel={rel} target="_blank">
              Apply on {job.attribution ? hostOf(job.apply_url) : "company site"}<Icon name="external" />
            </a>
          )}
          <dl>
            <div><dt>Pay</dt><dd className={pay ? "num" : undefined}>{pay ?? "Salary not stated"}</dd></div>
            <div><dt>Location</dt><dd>{job.location ?? "Location not specified"}</dd></div>
            {job.countries.length > 0 && <div><dt>Countries</dt><dd>{job.countries.map(countryName).join(", ")}</dd></div>}
            {level && level.key !== "unknown" && <div><dt>Level</dt><dd>{level.label}</dd></div>}
            {job.posted_at && <div><dt>Posted by the company</dt><dd>{formatDate(job.posted_at)}</dd></div>}
          </dl>
          <p className="source-note">
            {job.attribution ? `Listed ${job.attribution.text}. ` : `From ${job.company}’s careers page. `}
            Check details on the original posting before applying.
          </p>
        </aside>
      </div>
    </div>
  );
}
