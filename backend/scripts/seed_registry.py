"""PLAN 5.1: build backend/data/companies.json from job_search's registry and import it into `companies`.

Source: job_search/sources/job_sources.json (read-only): 373 entries; its 5 excluded_wrong_matches are already absent.
Two boards appear twice with different capitalisation (personio/hokify "Hokify"+"hokify", greenhouse/hubspot
"HubSpot"+"Hubspot"); they are merged into one entry each (first spelling kept) -> 371 unique (ats, slug).
job_search's region groups ("europe", "ai_global", ...) are kept as `job_search_groups` for reference only; they are not
Dataijob regions (those come from each job's location).
Import is idempotent: existing (ats, slug) rows are left as they are.
Run: uv run python scripts/seed_registry.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config, db  # noqa: E402

SRC = Path("C:/My files/Case_studies/job_search/sources/job_sources.json")
OUT = config.DATA / "companies.json"
STATUS = {"active": "active", "watchlist (board exists, no jobs today)": "watchlist"}


def build() -> list[dict]:
    raw = json.loads(SRC.read_text(encoding="utf-8"))["companies"]
    merged: dict[tuple, dict] = {}
    for c in raw:
        key = (c["ats"], c["slug"])
        if key in merged:
            m = merged[key]
            m["job_search_groups"] = sorted(set(m["job_search_groups"]) | set(c["regions"]))
            m["aliases"] = sorted(set(m.get("aliases", [])) | {c["company"]})
            continue
        merged[key] = {"name": c["company"], "ats": c["ats"], "slug": c["slug"], "status": STATUS[c["status"]],
                       "discovered_via": "job_search_seed", "job_search_groups": sorted(c["regions"])}
    return list(merged.values())


def main() -> int:
    if any(a in ("-h", "--help") for a in sys.argv[1:]):   # never run by accident when asked for help (7R, 2026-12-16)
        print(__doc__)
        return 0
    companies = build()
    OUT.write_text(json.dumps({"source": "job_search/sources/job_sources.json (2026-10-03)",
                               "companies": companies}, indent=1, ensure_ascii=False), encoding="utf-8")
    inserted = 0
    with db.connect() as conn:
        for c in companies:
            cur = conn.execute("""INSERT INTO companies (name, ats, slug, status, discovered_via)
                                  VALUES (%s, %s, %s, %s, %s) ON CONFLICT (ats, slug) DO NOTHING""",
                               (c["name"], c["ats"], c["slug"], c["status"], c["discovered_via"]))
            inserted += cur.rowcount
        total = conn.execute("SELECT count(*) AS n FROM companies").fetchone()["n"]
    print(f"companies.json: {len(companies)} entries; inserted now: {inserted}; companies table: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
