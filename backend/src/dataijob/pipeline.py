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
import hashlib
import json
import re
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from . import classify_llm, compensation, config, dates, db, normalise
from .classify_rules import AMBIGUOUS, NO, YES, classify as rules_classify
from .sources import ats

EXPIRE_AFTER_MISSES = 2          # D12
LLM_WORKERS = 4                  # parallel Claude calls; the cap check can overshoot by at most LLM_WORKERS - 1 calls
LOG = print


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def group_key(company: str, title: str) -> str:
    """Ported from job_search dupes.group_key: sha1(norm(company)|norm(title))."""
    return hashlib.sha1(f"{_norm(company)}|{_norm(title)}".encode()).hexdigest()


def merge_locations(*locations: str, limit: int = 300) -> str:
    """Ported from job_search dupes.merge_locations."""
    parts: list[str] = []
    for loc in locations:
        for p in (loc or "").split("|"):
            p = p.strip()
            if p and p.lower() not in {x.lower() for x in parts}:
                parts.append(p)
    out = " | ".join(parts)
    return out if len(out) <= limit else out[: limit - 1] + "…"


def listed_at(posted: datetime | None, first_seen: datetime, first_fetch: bool) -> datetime | None:
    """D7: posted_at capped at first_seen; no posted_at -> first_seen, except on a company's first fetch -> NULL
    (sorts last), so a new company's undated backlog never lands on top."""
    if posted is not None:
        return min(posted, first_seen)
    return None if first_fetch else first_seen


@dataclass
class Candidate:
    company_id: int
    company_name: str
    ats: str
    slug: str
    first_fetch: bool
    raw: ats.RawJob
    list_url: str
    rule_role: str | None
    seniority: str
    label: classify_llm.Label | None = None


@dataclass
class RunStats:
    per_source: dict = field(default_factory=lambda: defaultdict(Counter))
    totals: Counter = field(default_factory=Counter)
    failures: dict = field(default_factory=dict)        # source -> reason (failed fetches this run)

    def add(self, source: str, key: str, n: int = 1):
        self.per_source[source][key] += n
        self.totals[key] += n

    def as_json(self):
        return {"totals": dict(self.totals), "sources": {k: dict(v) for k, v in self.per_source.items()},
                "failures": self.failures}


def _fetch(company: dict, session) -> tuple[dict, ats.FetchResult | None, str | None]:
    try:
        return company, ats.fetch(company["ats"], company["slug"], session), None
    except ats.FetchError as e:
        return company, None, str(e)[:300]


def run(*, trigger: str = "manual", limit: int | None = None, fetch=None, classify=None) -> dict:
    """One pipeline run. `fetch` / `classify` are injectable for tests."""
    fetch = fetch or _fetch
    classify = classify or classify_llm.classify_jobs
    started = datetime.now(timezone.utc)
    stats = RunStats()
    with db.connect() as conn:
        run_id = conn.execute("INSERT INTO runs (trigger, started) VALUES (%s, %s) RETURNING id",
                              (trigger, started)).fetchone()["id"]
        companies = conn.execute("""SELECT id, name, ats, slug, first_fetched_at, last_job_count
                                    FROM companies WHERE status = 'active' ORDER BY id""").fetchall()
    if limit:
        companies = companies[:limit]
    error = None
    try:
        candidates, ok_sources = _collect(companies, fetch, stats, started)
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


def _collect(companies, fetch, stats: RunStats, started: datetime):
    session = ats.session()
    candidates: list[Candidate] = []
    ok_sources: list[str] = []
    with ThreadPoolExecutor(max_workers=config.INGEST_WORKERS) as ex:
        futures = [ex.submit(fetch, c, session) for c in companies]
        for f in as_completed(futures):
            c, res, err = f.result()
            source = f"{c['ats']}:{c['slug']}"
            had_jobs = (c["last_job_count"] or 0) > 0
            with db.connect() as conn:
                if err is not None or (res.status != "found" and had_jobs):
                    # D12: an error, or a board that had jobs and now says empty / not_found, is a failed fetch
                    reason = err or f"{res.status} after {c['last_job_count']} jobs"
                    conn.execute("UPDATE companies SET consecutive_failures = consecutive_failures + 1 WHERE id = %s",
                                 (c["id"],))
                    stats.add(source, "fetch_failed")
                    stats.failures[source] = reason[:200]
                    continue
                jobs = res.jobs
                stats.add(source, "fetched", len(jobs))
                first_fetch = c["first_fetched_at"] is None
                known = {r["external_url"] for r in conn.execute(
                    "SELECT external_url FROM jobs WHERE source = %s", (source,)).fetchall()}
                seen = [j.url for j in jobs if j.url in known]
                if seen:
                    conn.execute("UPDATE jobs SET last_seen = %s, missed_fetches = 0 WHERE external_url = ANY(%s)",
                                 (started, seen))
                    # a seen duplicate keeps its active twin alive (the job is still open in another location)
                    conn.execute("""UPDATE jobs SET last_seen = %s, missed_fetches = 0 WHERE id IN
                                    (SELECT dup_of FROM jobs WHERE external_url = ANY(%s) AND dup_of IS NOT NULL)""",
                                 (started, seen))
                stats.add(source, "seen_before", len(seen))
                for j in jobs:
                    if not j.url or j.url in known:
                        continue
                    r = rules_classify(j.title)
                    if r.is_data_ai == NO:
                        stats.add(source, "not_data_ai")
                        continue
                    candidates.append(Candidate(c["id"], c["name"], c["ats"], c["slug"], first_fetch, j, j.url,
                                                r.role if r.is_data_ai == YES else None, r.seniority,
                                                classify_llm.Label(True, r.role, "rules") if r.is_data_ai == YES else None))
                conn.execute("""UPDATE companies SET last_ok_at = %s, last_job_count = %s, consecutive_failures = 0,
                                first_fetched_at = COALESCE(first_fetched_at, %s) WHERE id = %s""",
                             (started, len(jobs), started, c["id"]))
                ok_sources.append(source)
    return candidates, ok_sources


def _details(candidates: list[Candidate], stats: RunStats):
    """Workable / SmartRecruiters list items carry no description (2.3). The list URL stays the job's identity."""
    todo = [c for c in candidates if c.ats in ats.NEEDS_DETAIL and c.raw.description_html is None]
    session = ats.session()
    for c in todo[: ats.DETAIL_CAP_PER_RUN]:
        try:
            ats.fetch_detail(c.ats, c.slug, c.raw, session)
            stats.add(f"{c.ats}:{c.slug}", "detail_fetched")
        except ats.FetchError:
            stats.add(f"{c.ats}:{c.slug}", "detail_failed")
    if len(todo) > ats.DETAIL_CAP_PER_RUN:
        stats.totals["detail_deferred"] += len(todo) - ats.DETAIL_CAP_PER_RUN


def _label(candidates: list[Candidate], classify, stats: RunStats):
    amb = [c for c in candidates if c.label is None]
    if not amb:
        return
    # Identical postings (same cache key: title + description excerpt) must go to the SAME worker: split across
    # workers they were sent twice and Claude answered differently (run 1, 2026-12-16: 3 Brex postings, one stored,
    # two dropped until run 2). One key -> one worker -> one answer, and no double payment.
    by_key: dict[str, list[Candidate]] = defaultdict(list)
    for c in amb:
        by_key[classify_llm.cache_key(c.raw.title, classify_llm.excerpt(c.raw.description_html))].append(c)
    chunks: list[list[Candidate]] = [[] for _ in range(LLM_WORKERS)]
    for i, group in enumerate(by_key.values()):
        chunks[i % LLM_WORKERS].extend(group)

    def work(chunk):
        try:
            return chunk, classify([(c.raw.title, c.raw.description_html) for c in chunk]), None
        except classify_llm.CapReached as e:
            return chunk, {}, f"cap: {e}"
        except Exception as e:                          # API outage etc.: these jobs wait for the next run
            return chunk, {}, f"{type(e).__name__}: {str(e)[:200]}"

    with ThreadPoolExecutor(max_workers=LLM_WORKERS) as ex:
        for chunk, labels, err in ex.map(work, [c for c in chunks if c]):
            if err:
                stats.totals[f"llm_error: {err[:80]}"] += 1
            for i, c in enumerate(chunk):
                c.label = labels.get(i)
                if c.label is None:
                    stats.add(f"{c.ats}:{c.slug}", "unlabelled_retry_next_run")


def _store(candidates: list[Candidate], stats: RunStats, started: datetime):
    with db.connect() as conn:
        for c in candidates:
            source = f"{c.ats}:{c.slug}"
            if c.label is None:
                continue
            if not c.label.is_data_ai:
                stats.add(source, "not_data_ai")
                continue
            j = c.raw
            loc = normalise.location(j.location_raw, j.country_hints, j.remote_hint)
            sal = compensation.parse(c.ats, j.compensation_raw)
            posted_s = dates.parse(j.posted_raw)
            posted = datetime.fromisoformat(posted_s) if posted_s else None
            gk = group_key(c.company_name, j.title)
            twin = conn.execute("""SELECT id, location_raw, countries, regions FROM jobs
                                   WHERE group_key = %s AND status = 'active' ORDER BY id LIMIT 1""", (gk,)).fetchone()
            row = dict(source=source, external_url=c.list_url, apply_url=j.apply_url or c.list_url,
                       company_id=c.company_id, company_name=c.company_name, title=j.title.strip()[:300],
                       description=normalise.clean_html(j.description_html), content_policy="full",
                       location_raw=(j.location_raw or "")[:300], countries=loc.countries, regions=loc.regions,
                       remote_type=loc.remote_type, salary_min=sal.min if sal else None,
                       salary_max=sal.max if sal else None, salary_currency=sal.currency if sal else None,
                       salary_period=sal.period if sal else None, role=c.label.role, seniority=c.seniority,
                       classified_by=c.label.source, posted_at=posted, first_seen=started, last_seen=started,
                       listed_at=listed_at(posted, started, c.first_fetch), group_key=gk,
                       status="duplicate" if twin else "active", dup_of=twin["id"] if twin else None)
            cols = ", ".join(row)
            conn.execute(f"INSERT INTO jobs ({cols}) VALUES ({', '.join(['%s'] * len(row))}) "
                         f"ON CONFLICT (external_url) DO NOTHING", list(row.values()))
            if twin:
                conn.execute("""UPDATE jobs SET location_raw = %s,
                                  countries = ARRAY(SELECT DISTINCT unnest(countries || %s::text[])),
                                  regions = ARRAY(SELECT DISTINCT unnest(regions || %s::text[]))
                                WHERE id = %s""",
                             (merge_locations(twin["location_raw"], j.location_raw), loc.countries, loc.regions,
                              twin["id"]))
                stats.add(source, "duplicates")
            else:
                stats.add(source, "stored")


def _expire(ok_sources: list[str], stats: RunStats, started: datetime):
    """D12: only sources fetched successfully this run; missing twice in a row -> expired."""
    if not ok_sources:
        return
    with db.connect() as conn:
        conn.execute("""UPDATE jobs SET missed_fetches = missed_fetches + 1
                        WHERE source = ANY(%s) AND status = 'active' AND last_seen < %s""", (ok_sources, started))
        rows = conn.execute("""UPDATE jobs SET status = 'expired', expired_at = %s
                               WHERE source = ANY(%s) AND status = 'active' AND missed_fetches >= %s
                               RETURNING source""", (started, ok_sources, EXPIRE_AFTER_MISSES)).fetchall()
    for r in rows:
        stats.add(r["source"], "expired")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    out = run(trigger="manual", limit=a.limit)
    print(json.dumps(out["totals"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
