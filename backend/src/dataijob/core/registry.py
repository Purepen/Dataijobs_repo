"""Load the versioned company registry (backend/data/companies.json) into the `companies` table (PLAN 12.1).

A clean install has an empty database; the worker calls `load()` after migrating, so the first run has companies
to fetch. Only missing (ats, slug) pairs are inserted: a company's later state in the database (watchlisted by source
health, fetch history) is never overwritten by the file. `discovery.promote` regenerates the file from the table.
Run: python -m dataijob.core.registry load
"""
from __future__ import annotations

import json
import sys

from . import config, db

REGISTRY = config.DATA / "companies.json"
STATUSES = {"active", "watchlist", "needs_review", "excluded"}


def load(path=REGISTRY) -> dict:
    companies = json.loads(path.read_text(encoding="utf-8"))["companies"]
    bad = [c for c in companies if not (c.get("name") and c.get("ats") and c.get("slug")) or c.get("status") not in STATUSES]
    if bad:
        raise ValueError(f"{len(bad)} registry rows lack name/ats/slug or have an unknown status, e.g. {bad[0]}")
    inserted = 0
    with db.connect() as conn:
        for c in companies:
            inserted += conn.execute(
                """INSERT INTO companies (name, ats, slug, website, status, discovered_via)
                   VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (ats, slug) DO NOTHING""",
                (c["name"], c["ats"], c["slug"], c.get("website"), c["status"], c.get("discovered_via"))).rowcount
        total = conn.execute("SELECT count(*) AS n FROM companies").fetchone()["n"]
    return {"in_file": len(companies), "inserted": inserted, "in_table": total}


def main(argv: list[str]) -> int:
    if argv[1:] != ["load"]:
        print("usage: python -m dataijob.core.registry load")
        return 2
    print(load())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
