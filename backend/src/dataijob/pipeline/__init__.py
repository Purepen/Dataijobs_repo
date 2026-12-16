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
from .run import main, run  # noqa: F401
from .types import EXPIRE_AFTER_MISSES, LLM_WORKERS, Candidate, RunStats, group_key, listed_at, merge_locations  # noqa: F401
