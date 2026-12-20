"""Pipeline stage 1–3: fetch every active company, decide success (D12), collect new candidates, fetch details."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from ..classify import llm as classify_llm
from ..classify.rules import NO, YES, classify as rules_classify
from .. import normalise
from ..core import config, db
from ..sources import ats
from ..sources.aggregators import AGGREGATORS
from .types import LOG, Candidate, RunStats


def _fetch(company: dict, session) -> tuple[dict, ats.FetchResult | None, str | None]:
    try:
        return company, ats.fetch(company["ats"], company["slug"], session), None
    except ats.FetchError as e:
        return company, None, str(e)[:300]

WATCHLIST_AFTER_FAILURES = 5        # PLAN 12.2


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
                    n = conn.execute("""UPDATE companies SET consecutive_failures = consecutive_failures + 1,
                                        last_attempt_at = %s WHERE id = %s RETURNING consecutive_failures""",
                                     (started, c["id"])).fetchone()["consecutive_failures"]
                    stats.add(source, "fetch_failed")
                    stats.failures[source] = reason[:200]
                    if n >= WATCHLIST_AFTER_FAILURES and conn.execute(
                            """UPDATE companies SET status = 'watchlist', watchlist_reason = 'failures'
                               WHERE id = %s AND status = 'active' RETURNING id""", (c["id"],)).fetchone():
                        # 12.2: its jobs can no longer be verified as open -> closed, reopened if the board recovers
                        closed = conn.execute("""UPDATE jobs SET status = 'expired', expired_at = %s,
                                                 expired_reason = 'source_unreachable'
                                                 WHERE source = %s AND status = 'active'""", (started, source)).rowcount
                        stats.add(source, "watchlisted")
                        stats.add(source, "closed_source_unreachable", closed)
                    continue
                jobs = res.jobs
                stats.add(source, "fetched", len(jobs))
                first_fetch = c["first_fetched_at"] is None
                known = {r["external_url"] for r in conn.execute(
                    "SELECT external_url FROM jobs WHERE source = %s", (source,)).fetchall()}
                seen = [j.url for j in jobs if j.url in known]
                if c.get("watchlist_reason") == "failures":       # 12.2: the board answers again
                    conn.execute("UPDATE companies SET status = 'active', watchlist_reason = NULL WHERE id = %s",
                                 (c["id"],))
                    stats.add(source, "recovered")
                if seen:
                    conn.execute("UPDATE jobs SET last_seen = %s, missed_fetches = 0 WHERE external_url = ANY(%s)",
                                 (started, seen))
                    reopened = conn.execute("""UPDATE jobs SET status = 'active', expired_at = NULL, expired_reason = NULL
                                               WHERE external_url = ANY(%s) AND status = 'expired'
                                               AND expired_reason = 'source_unreachable'""", (seen,)).rowcount
                    if reopened:
                        stats.add(source, "reopened", reopened)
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
                                last_attempt_at = %s, first_fetched_at = COALESCE(first_fetched_at, %s) WHERE id = %s""",
                             (started, len(jobs), started, started, c["id"]))
                ok_sources.append(source)
    return candidates, ok_sources

def _details(candidates: list[Candidate], stats: RunStats):
    """Workable / SmartRecruiters list items carry no description (2.3). The list URL stays the job's identity."""
    todo = [c for c in candidates if c.ats in ats.NEEDS_DETAIL and c.raw.description_html is None]
    session = ats.session()
    # Half the budget is kept for stored jobs still missing a description (a third until 14.1, 2026-12-20: in run 12
    # new jobs used all 600 fetches and the backlog grew 3,151 -> 3,545). New jobs get the rest, and any backfill
    # budget they leave. 300+ a run at 30-minute refreshes clears a 3,500 backlog in about 6 hours.
    backfill_reserve = ats.DETAIL_CAP_PER_RUN // 2
    new_cap = ats.DETAIL_CAP_PER_RUN - backfill_reserve
    for c in todo[:new_cap]:
        try:
            ats.fetch_detail(c.ats, c.slug, c.raw, session)
            stats.add(f"{c.ats}:{c.slug}", "detail_fetched")
        except ats.FetchError:
            stats.add(f"{c.ats}:{c.slug}", "detail_failed")
    if len(todo) > new_cap:
        stats.totals["detail_deferred"] += len(todo) - new_cap
    _backfill_details(stats, ats.DETAIL_CAP_PER_RUN - min(len(todo), new_cap), session)


def _detail_ref(ats_name: str, slug: str, url: str) -> dict | None:
    """Rebuild the detail reference from a stored posting URL (formats checked live 2026-12-18):
    Workable https://apply.workable.com/j/<SHORTCODE>; SmartRecruiters https://jobs.smartrecruiters.com/<slug>/<id>
    -> https://api.smartrecruiters.com/v1/companies/<slug>/postings/<id>."""
    tail = url.rstrip("/").rsplit("/", 1)[-1]
    if not tail:
        return None
    if ats_name == "workable":
        return {"shortcode": tail}
    if ats_name == "smartrecruiters" and tail.isdigit():
        return {"ref": f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{tail}"}
    return None


def _backfill_details(stats: RunStats, budget: int, session) -> None:
    """Stored Workable / SmartRecruiters jobs whose detail was deferred got no description, and later runs only
    fetched details for NEW jobs, so 3,087 live jobs had none after run 11 (2026-12-18). The run's leftover detail
    budget now fills them, newest first."""
    if budget <= 0:
        return
    with db.connect() as conn:
        rows = conn.execute("""SELECT id, source, external_url, title FROM jobs
                               WHERE status = 'active' AND description IS NULL
                                 AND split_part(source, ':', 1) = ANY(%s)
                               ORDER BY listed_at DESC NULLS LAST, id DESC LIMIT %s""",
                            (list(ats.NEEDS_DETAIL), budget)).fetchall()
    for r in rows:
        ats_name, slug = r["source"].split(":", 1)
        ref = _detail_ref(ats_name, slug, r["external_url"])
        if not ref:
            stats.add(r["source"], "backfill_unparseable")
            continue
        raw = ats.RawJob(title=r["title"], url=r["external_url"], apply_url=None, location_raw="",
                         description_html=None, posted_raw=None, source_meta=ref)
        try:
            ats.fetch_detail(ats_name, slug, raw, session)
        except ats.FetchError:
            stats.add(r["source"], "backfill_failed")
            continue
        if raw.description_html:
            with db.connect() as conn:
                conn.execute("""UPDATE jobs SET description = %s, apply_url = COALESCE(%s, apply_url)
                                WHERE id = %s AND description IS NULL""",
                             (normalise.clean_html(raw.description_html), raw.apply_url, r["id"]))
            stats.add(r["source"], "backfill_description")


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


# PLAN 12.4: aggregators that need an API key. Each is built only once its key exists AND it has its own terms entry
# in aggregator_terms.md (8.1); until then a run logs the skip instead of failing or guessing.
KEYED_AGGREGATORS = {"adzuna": ("ADZUNA_APP_ID", "ADZUNA_APP_KEY"), "careerjet": ("CAREERJET_AFFID",),
                     "jooble": ("JOOBLE_KEY",)}


def keyed_aggregator_status() -> dict[str, str]:
    out = {}
    for key, names in KEYED_AGGREGATORS.items():
        missing = [n for n in names if not getattr(config, n, None)]
        if missing:
            out[key] = f"skipped: no key ({', '.join(missing)})"
        elif key not in AGGREGATORS:
            out[key] = "skipped: key present, source not built yet (needs its 8.1 terms entry and fixtures)"
        else:
            out[key] = "enabled"
    return out


def _collect_aggregators(stats: RunStats, started: datetime, fetch=None):
    """Same safeguards as company boards (D12), for sources whose terms ALLOW display (aggregator_terms.md)."""
    fetch = fetch or _agg_fetch
    for key, status in keyed_aggregator_status().items():
        if status != "enabled":
            LOG(f"aggregator {key} {status}")
            stats.add(key, "skipped_no_key" if status.startswith("skipped: no key") else "skipped_not_built")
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
