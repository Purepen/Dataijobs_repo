"""Re-check identity for needs_review boards using the board's public page as extra evidence (PLAN 6.3).

Only rows with a known candidate website are re-checked: acceptance still requires the candidate's OWN domain on the
board. Rows without a domain (e.g. job_search's five known wrong matches) are left in review.
Run: uv run python -m dataijob.discovery.reverify
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..core import db
from .probe import board_page
from .verify import verify


def main() -> int:
    with db.connect() as conn:
        rows = conn.execute("""SELECT key, name, domain, ats, slug, board_name FROM discovery_state
                               WHERE identity = 'needs_review' AND domain IS NOT NULL""").fetchall()
    print(f"needs_review rows with a known domain: {len(rows)}", flush=True)

    def one(r):
        page = board_page(r["ats"], r["slug"])
        return r, verify(r["name"], r["domain"], r["board_name"], [page] if page else []), bool(page)

    changed, no_page = 0, 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        for f in as_completed([ex.submit(one, r) for r in rows]):
            r, (decision, reason), got = f.result()
            no_page += not got
            if decision != "needs_review":
                with db.connect() as conn:
                    conn.execute("UPDATE discovery_state SET identity = %s, identity_reason = %s WHERE key = %s",
                                 (decision, reason + " (board page)", r["key"]))
                changed += 1
    with db.connect() as conn:
        after = conn.execute("""SELECT identity, count(*) AS n FROM discovery_state WHERE status IN ('found','empty')
                                GROUP BY 1 ORDER BY 1""").fetchall()
    print(f"changed: {changed}; board page unavailable: {no_page}; identity now: "
          f"{', '.join(f'{a['identity']} {a['n']}' for a in after)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
