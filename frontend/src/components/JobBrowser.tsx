import { getFacets, listJobs } from "@/lib/api";
import { plural } from "@/lib/format";
import { activeCount, apiParams, describe, hrefWith, readFilters, type Filters, type SearchParams } from "@/lib/filters";
import { BrowseAside } from "@/components/BrowseAside";
import { EmptyState } from "@/components/EmptyState";
import { Finder } from "@/components/Finder";
import { FreshInk } from "@/components/FreshInk";
import { JobCard } from "@/components/JobCard";
import { Pager } from "@/components/Pager";
import { REGIONS, ROLES, byKey } from "@/lib/taxonomy";

const PAGE_SIZE = 20;

// The shared list page: search + filters, job cards, paging, browse column. `base` = filters the page itself sets
// (e.g. remote=remote on /remote, since=… on /today); `fixed` hides those from the form.
export async function JobBrowser({ path, title, lede, searchParams, base = {}, fixed = [], listTitle }: {
  path: string; title: string; lede: string; searchParams: SearchParams;
  base?: Record<string, string | undefined>; fixed?: (keyof Filters)[]; listTitle?: string;
}) {
  const filters = readFilters(searchParams);
  const cursor = typeof searchParams.cursor === "string" ? searchParams.cursor : undefined;
  const pageNo = Math.max(1, Number(searchParams.p) || 1);
  const [page, facets] = await Promise.all([
    listJobs({ ...apiParams(filters), ...base, cursor, limit: String(PAGE_SIZE) }),
    getFacets(),
  ]);
  const now = Date.now();
  const active = describe(path, filters);
  const n = activeCount(filters);
  return (
    <>
      <div className="wrap">
        <section className="pagehead" aria-labelledby="page-title">
          <h1 id="page-title">{title}</h1>
          <p className="lede">{lede}</p>
          <Finder action={path} filters={filters} countries={facets.country} fixed={fixed} />
        </section>
      </div>
      <div className="wrap layout">
        <section aria-labelledby="list-title">
          <div className="listhead">
            <h2 id="list-title">{listTitle ?? (n ? "Matching jobs" : "Latest jobs")}</h2>
            <p>{plural(page.total, "job")}{n ? `, ${plural(n, "filter")} on` : ""}</p>
          </div>
          {page.jobs.length === 0 ? (
            <EmptyState active={active} clearHref={path} />
          ) : (
            <>
              <ol className="cards">
                {page.jobs.map((j) => <JobCard key={j.id} job={j} now={now} />)}
              </ol>
              <FreshInk />
              <Pager shown={page.jobs.length} from={(pageNo - 1) * PAGE_SIZE + 1} total={page.total}
                     nextHref={page.next_cursor ? hrefWith(path, filters, { cursor: page.next_cursor, p: String(pageNo + 1) }) : null}
                     firstHref={cursor ? hrefWith(path, filters) : null} />
            </>
          )}
        </section>
        <BrowseAside facets={facets} currentRole={filters.role ?? byKey(ROLES, base.role)?.slug}
                     currentRegion={filters.region ?? byKey(REGIONS, base.region)?.slug} />
      </div>
    </>
  );
}
