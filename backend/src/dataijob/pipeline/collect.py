"""Pipeline stage 1–3: fetch every active company, decide success (D12), collect new candidates, fetch details."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from ..classify import llm as classify_llm
from ..classify.rules import NO, YES, classify as rules_classify
from ..core import config, db
from ..sources import ats
from ..sources.aggregators import AGGREGATORS
from .types import Candidate, RunStats


def _fetch(company: dict, session) -> tuple[dict, ats.FetchResult | None, str | None]:
    try:
        return company, ats.fetch(company["ats"], company["slug"], session), None
    except ats.FetchError as e:
        return company, None, str(e)[:300]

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


def parse_expiry(raw) -> datetime | None:
    """Source-published expiry. Unlike dates.parse (which rejects dates > 2 days ahead, right for "posted"), an expiry
    is normally in the future. Epoch seconds/ms or ISO; unparseable -> None."""
    if raw in (None, ""):
        return None
    try:
        if isinstance(raw, (int, float)) or str(raw).strip().isdigit():
            n = float(raw)
            return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, tz=timezone.utc)
        d = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def _agg_fetch(key: str, session) -> tuple[str, ats.FetchResult | None, str | None]:
    try:
        return key, AGGREGATORS[key](session), None
    except ats.FetchError as e:
        return key, None, str(e)[:300]


def _collect_aggregators(stats: RunStats, started: datetime, fetch=None):
    """Same safeguards as company boards (D12), for sources whose terms ALLOW display (aggregator_terms.md)."""
    fetch = fetch or _agg_fetch
    with db.connect() as conn:
        sources = conn.execute("""SELECT key, content_policy, first_fetched_at, last_job_count FROM sources
                                  WHERE kind = 'aggregator' AND enabled AND terms_decision = 'allow' ORDER BY key""").fetchall()
    candidates: list[Candidate] = []
    ok_sources: list[str] = []
    session = ats.session()
    for src in sources:
        key, res, err = fetch(src["key"], session)
        had_jobs = (src["last_job_count"] or 0) > 0
        with db.connect() as conn:
            if err is not None or (res.status != "found" and had_jobs):
                conn.execute("UPDATE sources SET consecutive_failures = consecutive_failures + 1 WHERE key = %s", (key,))
                stats.add(key, "fetch_failed")
                stats.failures[key] = (err or f"{res.status} after {src['last_job_count']} jobs")[:200]
                continue
            jobs = res.jobs
            stats.add(key, "fetched", len(jobs))
            first_fetch = src["first_fetched_at"] is None
            known = {r["external_url"] for r in conn.execute(
                "SELECT external_url FROM jobs WHERE source = %s", (key,)).fetchall()}
            seen = [j.url for j in jobs if j.url in known]
            if seen:
                conn.execute("UPDATE jobs SET last_seen = %s, missed_fetches = 0 WHERE external_url = ANY(%s)",
                             (started, seen))
            stats.add(key, "seen_before", len(seen))
            for j in jobs:
                if not j.url or j.url in known:
                    continue
                exp = parse_expiry(j.expires_raw)
                if exp and exp < started:
                    stats.add(key, "expired_at_source")
                    continue
                r = rules_classify(j.title)
                if r.is_data_ai == NO:
                    stats.add(key, "not_data_ai")
                    continue
                candidates.append(Candidate(None, j.company or "", "aggregator", key, first_fetch, j, j.url,
                                            r.role if r.is_data_ai == YES else None, r.seniority,
                                            classify_llm.Label(True, r.role, "rules") if r.is_data_ai == YES else None,
                                            content_policy=src["content_policy"], source_key=key))
            conn.execute("""UPDATE sources SET last_ok_at = %s, last_job_count = %s, consecutive_failures = 0,
                            first_fetched_at = COALESCE(first_fetched_at, %s) WHERE key = %s""",
                         (started, len(jobs), started, key))
            ok_sources.append(key)
    return candidates, ok_sources
