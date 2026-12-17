import Link from "next/link";
import { Icon } from "@/components/Icon";

// Keyset pagination (API cursor): "Next jobs" carries the cursor and the page number, "Back to newest" restarts.
export function Pager({ shown, from, total, nextHref, firstHref }:
  { shown: number; from: number; total: number; nextHref: string | null; firstHref: string | null }) {
  if (!nextHref && !firstHref) return null;
  return (
    <nav className="pager" aria-label="More jobs">
      <p className="num">{from.toLocaleString("en")}–{(from + shown - 1).toLocaleString("en")} of {total.toLocaleString("en")}</p>
      <div className="more-actions">
        {firstHref && <Link className="btn btn-quiet" href={firstHref}><Icon name="arrowLeft" />Back to newest</Link>}
        {nextHref && <Link className="btn btn-quiet" href={nextHref}>Next jobs<Icon name="arrowRight" /></Link>}
      </div>
    </nav>
  );
}
