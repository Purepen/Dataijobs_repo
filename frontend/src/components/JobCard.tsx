import Link from "next/link";
import type { JobSummary } from "@/lib/api";
import { formatListed, formatSalary, jobPath } from "@/lib/format";
import { ROLES, WORK_MODES, byKey, familyOf } from "@/lib/taxonomy";
import { CompanyBadge } from "@/components/CompanyBadge";
import { Icon } from "@/components/Icon";

// One bordered card per job (DESIGN.md section 3). The title link stretches over the whole card.
export function JobCard({ job, now }: { job: JobSummary; now: number }) {
  const pay = formatSalary(job.salary);
  const role = byKey(ROLES, job.role);
  const mode = byKey(WORK_MODES, job.remote_type);
  return (
    <li className={`card fam-${familyOf(job.role)}`} data-listed={job.listed_at ?? undefined}>
      <CompanyBadge company={job.company} logoId={job.logo_id} />
      <div>
        <h3>
          <Link className="card-link" href={jobPath(job.id, job.title)}>{job.title}</Link>
        </h3>
        <p className="company">at <b>{job.company}</b></p>
        {job.summary && <p className="summary">{job.summary}</p>}
        <div className="facts">
          <span className="fact when">
            <Icon name="calendar" />
            <time dateTime={job.listed_at ?? undefined}>{formatListed(job.listed_at, now)}</time>
          </span>
          {job.location && <span className="fact"><Icon name="pin" />{job.location}</span>}
          {pay && <span className="fact pay num"><Icon name="pay" />{pay}</span>}
          {mode && <span className="mode">{mode.label}</span>}
          {role && <span className="tag">{role.label}</span>}
        </div>
      </div>
    </li>
  );
}
