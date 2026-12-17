import Link from "next/link";
import { Icon } from "@/components/Icon";

// 10.5: an empty result says which filter to loosen, with one link per filter that removes just that one.
export function EmptyState({ active, clearHref, scope }:
  { active: { label: string; removeHref: string }[]; clearHref: string; scope?: string }) {
  return (
    <div className="empty" role="status">
      <h2>No jobs match {active.length > 1 ? "all of these filters" : "this filter"}{scope ? ` ${scope}` : ""}</h2>
      {active.length > 0 ? (
        <>
          <p>Remove one to see more jobs:</p>
          <ul>
            {active.map((a) => (
              <li key={a.removeHref}>
                <Link className="chip-remove" href={a.removeHref} aria-label={`Remove filter ${a.label}`}>
                  {a.label} <Icon name="close" />
                </Link>
              </li>
            ))}
          </ul>
          <Link className="textlink" href={clearHref}>Clear all filters</Link>
        </>
      ) : (
        <p>Nothing has been listed here yet. New jobs arrive every few hours.</p>
      )}
    </div>
  );
}
