import type { FacetTerm } from "@/lib/api";
import { countryName } from "@/lib/format";
import type { Filters } from "@/lib/filters";
import { REGIONS, ROLES, SENIORITY, WORK_MODES } from "@/lib/taxonomy";
import { Icon } from "@/components/Icon";

// URL-driven search and filters (PLAN 10.5): a plain GET form, so it works without JavaScript and every result is a
// URL. `fixed` names filters the page itself sets (e.g. /remote), which are not offered again.
export function Finder({ action, filters, countries, fixed = [] }:
  { action: string; filters: Filters; countries: FacetTerm[]; fixed?: (keyof Filters)[] }) {
  const moreActive = !!(filters.seniority || filters.region || filters.remote || filters.pay || filters.company);
  const byName = [...countries].sort((a, b) => countryName(a.key).localeCompare(countryName(b.key)));
  return (
    <form className="finder-wrap" method="get" action={action} role="search">
      <div className="finder">
        <label className="field">
          <Icon name="search" />
          <span className="visually-hidden">Search jobs</span>
          <input type="search" name="q" defaultValue={filters.q} placeholder="Title, skill or company"
                 autoComplete="off" enterKeyHint="search" />
        </label>
        {!fixed.includes("role") && (
          <label className="field">
            <span className="visually-hidden">Role</span>
            <select name="role" defaultValue={filters.role ?? ""}>
              <option value="">Any role</option>
              {ROLES.map((r) => <option key={r.slug} value={r.slug}>{r.label}</option>)}
            </select>
          </label>
        )}
        {!fixed.includes("country") && (
          <label className="field">
            <Icon name="pin" />
            <span className="visually-hidden">Country</span>
            <select name="country" defaultValue={filters.country ?? ""}>
              <option value="">Any country</option>
              {byName.map((c) => (
                <option key={c.key} value={c.key.toLowerCase()}>{countryName(c.key)} ({c.count})</option>
              ))}
            </select>
          </label>
        )}
        <button className="btn" type="submit">Find jobs</button>
      </div>
      <details className="more" open={moreActive}>
        <summary>More filters</summary>
        <div className="more-grid">
          {!fixed.includes("seniority") && (
            <label className="stack">Seniority
              <span className="field">
                <select name="seniority" defaultValue={filters.seniority ?? ""}>
                  <option value="">Any level</option>
                  {SENIORITY.map((s) => <option key={s.slug} value={s.slug}>{s.label}</option>)}
                </select>
              </span>
            </label>
          )}
          {!fixed.includes("region") && (
            <label className="stack">Region
              <span className="field">
                <select name="region" defaultValue={filters.region ?? ""}>
                  <option value="">Anywhere</option>
                  {REGIONS.map((r) => <option key={r.slug} value={r.slug}>{r.label}</option>)}
                </select>
              </span>
            </label>
          )}
          {!fixed.includes("remote") && (
            <label className="stack">Work mode
              <span className="field">
                <select name="remote" defaultValue={filters.remote ?? ""}>
                  <option value="">Any</option>
                  {WORK_MODES.map((m) => <option key={m.slug} value={m.slug}>{m.label}</option>)}
                </select>
              </span>
            </label>
          )}
          <label className="check">
            <input type="checkbox" name="pay" value="1" defaultChecked={!!filters.pay} />
            Only jobs that state pay
          </label>
          {filters.company && <input type="hidden" name="company" value={filters.company} />}
          <div className="more-actions">
            <button className="btn btn-quiet" type="submit">Apply filters</button>
            <a className="textlink" href={action}>Clear all</a>
          </div>
        </div>
      </details>
    </form>
  );
}
