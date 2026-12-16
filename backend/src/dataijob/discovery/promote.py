"""Promote probe results into the registry (PLAN 6.4) and regenerate backend/data/companies.json.

Rules (decided 2026-12-16):
  active     found board, identity ACCEPTED, and (>= 1 title the rules call data/AI, or a YC AI/data tag)
  watchlist  identity accepted but no data/AI signal yet, or an empty board
  not added  identity rejected or needs_review (listed for a human), not_found, error
Existing (ats, slug) rows are never overwritten (ON CONFLICT DO NOTHING); the seed keeps its own status.
Run: uv run python -m dataijob.discovery.promote
"""
from __future__ import annotations

import json
import sys

from ..core import config, db

# Tag values read from the yc-oss data (2026-12-16), Active/Public companies. Left out on purpose: "Data Labeling"
# (annotation is outside the taxonomy) and "AI-Enhanced Learning" (edtech that uses AI).
AI_TAGS = {"AI", "Generative AI", "Machine Learning", "AI Assistant", "Analytics", "Data Engineering", "Computer Vision",
           "Conversational AI", "Deep Learning", "AI-powered Drug Discovery", "Big Data", "Data Science",
           "Data Visualization", "ML", "NLP", "Swarm AI"}


def decide(row: dict) -> str | None:
    """'active' | 'watchlist' | None (not added)."""
    if row["status"] not in ("found", "empty") or row["identity"] != "accepted":
        return None
    if row["status"] == "empty":
        return "watchlist"
    meta = row.get("meta") or {}
    tagged = bool(AI_TAGS & set(meta.get("tags") or [])) or bool(meta.get("ai_list"))   # YC tags, or an AI list (7.3)
    return "active" if (row["data_ai_yes"] or 0) >= 1 or tagged else "watchlist"


def main() -> int:
    added = {"active": 0, "watchlist": 0}
    review = []
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM discovery_state WHERE source <> 'seed'").fetchall()
        for r in rows:
            d = decide(r)
            if r["status"] in ("found", "empty") and r["identity"] in ("needs_review", "rejected"):
                review.append({"key": r["key"], "name": r["name"], "ats": r["ats"], "slug": r["slug"],
                               "board_name": r["board_name"], "identity": r["identity"], "reason": r["identity_reason"],
                               "jobs_total": r["jobs_total"], "data_ai_yes": r["data_ai_yes"]})
            if not d:
                continue
            cur = conn.execute("""INSERT INTO companies (name, ats, slug, website, status, discovered_via)
                                  VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (ats, slug) DO NOTHING""",
                               (r["name"], r["ats"], r["slug"], r["domain"], d, r["source"]))
            added[d] += cur.rowcount
        reg = conn.execute("""SELECT name, ats, slug, website, status, discovered_via FROM companies
                              ORDER BY discovered_via, name""").fetchall()
        counts = conn.execute("SELECT status, count(*) AS n FROM companies GROUP BY 1 ORDER BY 1").fetchall()
    (config.DATA / "companies.json").write_text(json.dumps(
        {"source": "companies table (seed from job_search + discovery)", "companies": [dict(r) for r in reg]},
        indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    (config.DATA / "discovery_review.json").write_text(json.dumps(review, indent=1, ensure_ascii=False),
                                                       encoding="utf-8")
    print(f"added now: {added}; registry: {', '.join(f'{c['status']} {c['n']}' for c in counts)}; "
          f"needs a human look: {len(review)} (backend/data/discovery_review.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
