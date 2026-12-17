"""Ingestion pipeline (PLAN 5.2–5.4): fetch -> classify -> normalise -> store/dedupe -> expire.

One run:
  1. fetch every active company's ATS feed (INGEST_WORKERS threads)
  2. per company: decide success (D12 guard), mark known URLs as seen, collect NEW jobs that rules call yes/ambiguous
     (rules "no" is counted, never stored)
  3. detail fetch for Workable / SmartRecruiters candidates (capped)
  4. Claude for ambiguous candidates (cache first; LLM_WORKERS threads). Unlabelled (cap, refusal, error) = not listed
     yet, retried next run — never treated as "no"
  5. insert data/AI jobs: normalised location / salary / description; same company + title as an active job ->
     stored as a duplicate of it, its location merged in (one row per job, 5.3)
  6. expiry (5.4, D12): only for companies whose fetch succeeded; a job missing from 2 consecutive successful fetches
     expires. A company that had jobs and now returns empty / not_found is a FAILED fetch, not "all closed".
  7. company bookkeeping and the `runs` row (per-source counts)
Run once: uv run python -m dataijob.pipeline --once [--limit N]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from ..classify import llm as classify_llm
from ..core import db
from .collect import _collect, _collect_aggregators, _details, _fetch
from .expire import _expire
from .label import _label
from .store import _store
from .types import LOG, RunStats


def run(*, trigger: str = "manual", limit: int | None = None, fetch=None, classify=None,
        aggregator_fetch=None, aggregators_only: bool = False) -> dict:
    """One pipeline run. `fetch` / `classify` are injectable for tests."""
    fetch = fetch or _fetch
    classify = classify or classify_llm.classify_jobs
    started = datetime.now(timezone.utc)
    stats = RunStats()
    with db.connect() as conn:
        run_id = conn.execute("INSERT INTO runs (trigger, started) VALUES (%s, %s) RETURNING id",
                              (trigger, started)).fetchone()["id"]
        # active companies, plus those watchlisted by source health (12.2) once a day, to see if they recovered
        companies = conn.execute("""SELECT id, name, ats, slug, first_fetched_at, last_job_count, watchlist_reason
                                    FROM companies WHERE status = 'active'
                                       OR (status = 'watchlist' AND watchlist_reason = 'failures'
                                           AND (last_attempt_at IS NULL OR last_attempt_at < %s - interval '24 hours'))
                                    ORDER BY id""", (started,)).fetchall()
    if limit:
        companies = companies[:limit]
    if aggregators_only:                                # live check of aggregators without the long company sweep
        companies = []
    error = None
    try:
        candidates, ok_sources = _collect(companies, fetch, stats, started)
        agg_candidates, agg_ok = _collect_aggregators(stats, started, aggregator_fetch)
        candidates, ok_sources = candidates + agg_candidates, ok_sources + agg_ok
        _details(candidates, stats)
        _label(candidates, classify, stats)
        _store(candidates, stats, started)
        _expire(ok_sources, stats, started)
    except Exception as e:                              # the run row records the failure; the worker keeps going
        error = f"{type(e).__name__}: {e}"[:1000]
        raise
    finally:
        with db.connect() as conn:
            conn.execute("UPDATE runs SET finished = now(), counts = %s, error = %s WHERE id = %s",
                         (Jsonb(stats.as_json()), error, run_id))
    LOG(f"run {run_id} done: {dict(stats.totals)}")
    return {"run_id": run_id, **stats.as_json()}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--aggregators-only", action="store_true")
    a = ap.parse_args(argv)
    out = run(trigger="manual", limit=a.limit, aggregators_only=a.aggregators_only)
    print(json.dumps(out["totals"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
