import { initials } from "@/lib/format";

// The company's own logo when one is stored (PLAN 11.7), else its initials tinted by job family.
export function CompanyBadge({ company, logoId }: { company: string; logoId: number | null | undefined }) {
  if (logoId) {
    return (
      <div className="badge badge-logo">
        {/* eslint-disable-next-line @next/next/no-img-element -- small, already-optimised PNG from our own host */}
        <img src={`/logos/${logoId}`} width={56} height={56} alt="" loading="lazy" decoding="async" />
      </div>
    );
  }
  return <div className="badge" aria-hidden="true">{initials(company)}</div>;
}
