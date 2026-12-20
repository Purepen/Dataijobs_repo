"""Pipeline (PLAN 5.2–5.4) against a SEPARATE database, dataijob_test: real tables, fake feeds, no network.
The production database is never touched (GUARDRAILS: test data reaching production)."""
from datetime import datetime, timezone

import pytest

from dataijob import pipeline
from dataijob.core import config, db
from dataijob.sources import ats

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="needs the local Postgres")
TEST_URL = (config.DATABASE_URL or "").rsplit("/", 1)[0] + "/dataijob_test"


@pytest.fixture
def test_db(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", TEST_URL)
    db.migrate()
    with db.connect() as c:
        c.execute("TRUNCATE jobs, companies, runs, llm_cache, llm_usage, sources RESTART IDENTITY CASCADE")
        # (sources emptied: no test may reach a real aggregator; aggregator tests insert their own row)
        c.execute("INSERT INTO companies (name, ats, slug, status) VALUES ('Acme AI', 'greenhouse', 'acme', 'active')")
    yield
    with db.connect() as c:
        assert c.execute("SELECT current_database() AS d").fetchone()["d"] == "dataijob_test"


def job(title, url, location="Berlin", posted=None):
    return ats.RawJob(title=title, url=url, apply_url=url, location_raw=location,
                      description_html="<p>" + "Build data pipelines. " * 20 + "</p>", posted_raw=posted)


def feeds(*results):
    """fetch() fake: returns the given results run after run (FetchResult, or an Exception to simulate an error)."""
    it = iter(results)

    def fetch(company, session):
        r = next(it)
        if isinstance(r, Exception):
            return company, None, str(r)
        return company, r, None
    return fetch


def no_llm(jobs):
    raise AssertionError("these titles are rules-decided; the LLM must not be called")


def rows(sql="SELECT * FROM jobs ORDER BY id"):
    with db.connect() as c:
        return c.execute(sql).fetchall()


# --- 5.3 dedupe + listed_at -----------------------------------------------------------------------------------------

def test_same_job_in_three_cities_is_one_active_row(test_db):
    res = ats.FetchResult("found", [job("Senior Data Engineer", "u/1", "Berlin"),
                                    job("Senior Data Engineer", "u/2", "London"),
                                    job("Senior Data Engineer", "u/3", "Paris")])
    pipeline.run(fetch=feeds(res), classify=no_llm)
    active = rows("SELECT * FROM jobs WHERE status='active'")
    assert len(active) == 1
    assert active[0]["location_raw"] == "Berlin | London | Paris"
    assert sorted(active[0]["countries"]) == ["DE", "FR", "GB"]
    assert len(rows("SELECT * FROM jobs WHERE status='duplicate'")) == 2


def test_listed_at_first_fetch_vs_later(test_db):
    first = ats.FetchResult("found", [job("Data Engineer", "u/a"),
                                      job("Data Scientist", "u/b", posted="2026-11-01T10:00:00+00:00")])
    pipeline.run(fetch=feeds(first), classify=no_llm)
    by_url = {r["external_url"]: r for r in rows()}
    assert by_url["u/a"]["listed_at"] is None                                   # first fetch, undated -> sorts last
    assert by_url["u/b"]["listed_at"] == datetime(2026, 11, 1, 10, tzinfo=timezone.utc)
    second = ats.FetchResult("found", first.jobs + [job("ML Engineer", "u/c")])
    pipeline.run(fetch=feeds(second), classify=no_llm)
    c = {r["external_url"]: r for r in rows()}["u/c"]
    assert c["listed_at"] == c["first_seen"]                                    # later run, undated -> first_seen


def test_republished_date_is_capped_at_first_seen(test_db):
    future_posted = "2099-01-01T00:00:00+00:00"                                 # dates.parse rejects > now+2d
    pipeline.run(fetch=feeds(ats.FetchResult("found", [job("Data Engineer", "u/x", posted=future_posted)])),
                 classify=no_llm)
    r = rows()[0]
    assert r["posted_at"] is None
    soon = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    pipeline.run(fetch=feeds(ats.FetchResult("found", [job("Data Scientist", "u/y", posted=soon)])), classify=no_llm)
    y = {r["external_url"]: r for r in rows()}["u/y"]
    assert y["listed_at"] <= y["first_seen"]


# --- 5.4 expiry --------------------------------------------------------------------------------------------------------

def test_fetch_error_expires_nothing(test_db):
    jobs = [job("Data Engineer", "u/1"), job("Data Scientist", "u/2")]
    pipeline.run(fetch=feeds(ats.FetchResult("found", jobs)), classify=no_llm)
    for _ in range(3):
        out = pipeline.run(fetch=feeds(RuntimeError("HTTP 503")), classify=no_llm)
        assert out["totals"].get("fetch_failed") == 1
    assert [r["status"] for r in rows()] == ["active", "active"]


def test_job_missing_twice_expires_exactly_that_job(test_db):
    jobs = [job("Data Engineer", "u/1"), job("Data Scientist", "u/2"), job("ML Engineer", "u/3")]
    pipeline.run(fetch=feeds(ats.FetchResult("found", jobs)), classify=no_llm)
    minus = ats.FetchResult("found", jobs[:2])
    pipeline.run(fetch=feeds(minus), classify=no_llm)
    assert all(r["status"] == "active" for r in rows())                        # one miss is not enough
    pipeline.run(fetch=feeds(minus), classify=no_llm)
    status = {r["external_url"]: r["status"] for r in rows()}
    assert status == {"u/1": "active", "u/2": "active", "u/3": "expired"}


@pytest.mark.parametrize("bad", ["empty", "not_found"])
def test_board_that_had_jobs_then_empty_is_a_failed_fetch(test_db, bad):
    jobs = [job("Data Engineer", "u/1")]
    pipeline.run(fetch=feeds(ats.FetchResult("found", jobs)), classify=no_llm)
    for _ in range(3):
        out = pipeline.run(fetch=feeds(ats.FetchResult(bad, [])), classify=no_llm)
        assert out["totals"].get("fetch_failed") == 1
    assert rows()[0]["status"] == "active"
    with db.connect() as c:
        assert c.execute("SELECT consecutive_failures FROM companies").fetchone()["consecutive_failures"] == 3


def test_seen_duplicate_keeps_its_twin_alive(test_db):
    a, b = job("Data Engineer", "u/1", "Berlin"), job("Data Engineer", "u/2", "London")
    pipeline.run(fetch=feeds(ats.FetchResult("found", [a, b])), classify=no_llm)
    for _ in range(2):                                                          # Berlin posting gone, London stays
        pipeline.run(fetch=feeds(ats.FetchResult("found", [b, job("Data Scientist", "u/9")])), classify=no_llm)
    assert {r["external_url"]: r["status"] for r in rows()}["u/1"] == "active"


# --- classification paths ---------------------------------------------------------------------------------------------

def test_rules_no_is_not_stored_and_unlabelled_waits(test_db):
    from dataijob.classify import llm as classify_llm
    res = ats.FetchResult("found", [job("Account Executive", "u/1"), job("Research Engineer - Inference", "u/2")])
    out = pipeline.run(fetch=feeds(res), classify=lambda jobs: {})              # LLM returns nothing (e.g. cap)
    assert rows() == []
    assert out["totals"]["not_data_ai"] == 1 and out["totals"]["unlabelled_retry_next_run"] == 1
    res2 = ats.FetchResult("found", res.jobs)
    pipeline.run(fetch=feeds(res2),
                 classify=lambda jobs: {i: classify_llm.Label(True, "research_scientist", "llm") for i in range(len(jobs))})
    r = rows()
    assert len(r) == 1 and r[0]["role"] == "research_scientist" and r[0]["classified_by"] == "llm"


def test_run_row_records_counts(test_db):
    pipeline.run(fetch=feeds(ats.FetchResult("found", [job("Data Engineer", "u/1")])), classify=no_llm)
    run = rows("SELECT * FROM runs")[0]
    assert run["finished"] is not None and run["error"] is None
    assert run["counts"]["totals"]["stored"] == 1 and run["counts"]["sources"]["greenhouse:acme"]["fetched"] == 1


def test_identical_postings_are_classified_in_one_call(test_db, monkeypatch):
    """Regression (run 1, 2026-12-16): identical postings split across LLM workers got different answers."""
    from dataijob.classify import llm as classify_llm
    calls = []

    def classify(jobs):
        calls.append([t for t, _ in jobs])
        return {i: classify_llm.Label(True, "data_engineer", "llm") for i in range(len(jobs))}
    same = [job("Staff Software Engineer, Product Data Platform", f"u/{i}", city)
            for i, city in enumerate(["Berlin", "London", "Paris", "Madrid", "Rome"])]
    others = [job(f"Research Engineer - Inference {i}", f"v/{i}") for i in range(7)]
    pipeline.run(fetch=feeds(ats.FetchResult("found", same + others)), classify=classify)
    holding = [c for c in calls if "Staff Software Engineer, Product Data Platform" in c]
    assert len(holding) == 1 and holding[0].count("Staff Software Engineer, Product Data Platform") == 5
    assert len(rows("SELECT * FROM jobs WHERE status='active'")) == 1 + 7



# --- 8.3 aggregators: the company's own board wins ------------------------------------------------------------------

def agg_job(title, url, company="Acme AI", expires=None):
    j = job(title, url, "Remote: Germany")
    j.company, j.expires_raw = company, expires
    return j


def with_aggregator(key="himalayas"):
    with db.connect() as c:
        c.execute("""INSERT INTO sources (key, kind, content_policy, enabled, terms_decision)
                     VALUES (%s, 'aggregator', 'snippet', true, 'allow')""", (key,))


def agg_feeds(*results):
    it = iter(results)
    return lambda key, session: (key, next(it), None)


EMPTY_ATS = ats.FetchResult("empty", [])


def test_ats_first_then_aggregator_copy_is_a_duplicate(test_db):
    with_aggregator()
    pipeline.run(fetch=feeds(ats.FetchResult("found", [job("Senior Data Engineer", "u/1")])), classify=no_llm,
                 aggregator_fetch=agg_feeds(ats.FetchResult("found", [agg_job("Senior Data Engineer", "h/1")])))
    by = {r["external_url"]: r for r in rows()}
    assert by["u/1"]["status"] == "active" and by["u/1"]["content_policy"] == "full"
    assert by["h/1"]["status"] == "duplicate" and by["h/1"]["dup_of"] == by["u/1"]["id"]


def test_aggregator_first_then_company_posting_takes_over(test_db):
    with_aggregator()
    pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm,
                 aggregator_fetch=agg_feeds(ats.FetchResult("found", [agg_job("Senior Data Engineer", "h/1")])))
    assert [(r["external_url"], r["status"], r["content_policy"]) for r in rows()] == [("h/1", "active", "snippet")]
    pipeline.run(fetch=feeds(ats.FetchResult("found", [job("Senior Data Engineer", "u/1")])), classify=no_llm,
                 aggregator_fetch=agg_feeds(ats.FetchResult("found", [agg_job("Senior Data Engineer", "h/1")])))
    by = {r["external_url"]: r for r in rows()}
    assert by["u/1"]["status"] == "active" and by["u/1"]["content_policy"] == "full"
    assert by["h/1"]["status"] == "duplicate" and by["h/1"]["dup_of"] == by["u/1"]["id"]
    assert len(rows("SELECT * FROM jobs WHERE status='active'")) == 1


def test_aggregator_jobs_are_snippets_with_source_key(test_db):
    with_aggregator()
    pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm,
                 aggregator_fetch=agg_feeds(ats.FetchResult("found", [agg_job("Data Scientist", "h/2", "Beta Labs")])))
    r = rows()[0]
    assert r["source"] == "himalayas" and r["content_policy"] == "snippet" and r["company_id"] is None
    assert r["company_name"] == "Beta Labs" and len(r["description"]) <= 300 and "<" not in r["description"]


def test_source_expiry_is_respected(test_db):
    with_aggregator()
    past, soon = "1700000000", str(int(datetime.now(timezone.utc).timestamp()) + 2)
    pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm, aggregator_fetch=agg_feeds(ats.FetchResult("found", [
        agg_job("Data Scientist", "h/old", expires=past), agg_job("Data Engineer", "h/soon", expires=soon)])))
    assert [r["external_url"] for r in rows()] == ["h/soon"]            # already expired at source: never stored
    import time as _t
    _t.sleep(3)
    pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm, aggregator_fetch=agg_feeds(ats.FetchResult("found", [
        agg_job("Data Engineer", "h/soon", expires=soon)])))
    assert rows()[0]["status"] == "expired"                            # removed once its published expiry passed


def test_failing_aggregator_expires_nothing(test_db):
    with_aggregator()
    pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm,
                 aggregator_fetch=agg_feeds(ats.FetchResult("found", [agg_job("Data Engineer", "h/1")])))
    for _ in range(3):
        out = pipeline.run(fetch=feeds(EMPTY_ATS), classify=no_llm,
                           aggregator_fetch=lambda key, s: (key, None, "HTTP 503"))
        assert out["failures"].get("himalayas") == "HTTP 503"
    assert rows()[0]["status"] == "active"


# --- 12.2 source health -------------------------------------------------------------------------------------------

def test_company_is_watchlisted_after_5_failed_runs_not_before_and_recovers(test_db):
    ok = ats.FetchResult("found", [job("Data Engineer", "u/h1")])
    pipeline.run(fetch=feeds(ok), classify=no_llm)
    company = lambda: rows("SELECT status, watchlist_reason, consecutive_failures FROM companies")[0]
    for n in range(1, 5):
        pipeline.run(fetch=feeds(RuntimeError("boom")), classify=no_llm)
        assert company()["status"] == "active" and company()["consecutive_failures"] == n
        assert rows("SELECT status FROM jobs")[0]["status"] == "active"           # D12: failures expire nothing
    out = pipeline.run(fetch=feeds(RuntimeError("boom")), classify=no_llm)
    assert company() == {"status": "watchlist", "watchlist_reason": "failures", "consecutive_failures": 5}
    j = rows("SELECT status, expired_reason FROM jobs")[0]
    assert (j["status"], j["expired_reason"]) == ("expired", "source_unreachable")
    assert out["totals"]["watchlisted"] == 1
    # not retried within 24 h
    calls = []
    def spy(c, s):
        calls.append(c["slug"])
        return c, ok, None
    pipeline.run(fetch=spy, classify=no_llm)
    assert calls == []
    # a day later it is retried; the board answers -> active again, the still-posted job reopens
    with db.connect() as c:
        c.execute("UPDATE companies SET last_attempt_at = last_attempt_at - interval '25 hours'")
    pipeline.run(fetch=spy, classify=no_llm)
    assert calls == ["acme"]
    assert company() == {"status": "active", "watchlist_reason": None, "consecutive_failures": 0}
    j = rows("SELECT status, expired_reason, expired_at FROM jobs")[0]
    assert (j["status"], j["expired_reason"], j["expired_at"]) == ("active", None, None)


def test_source_health_view_lists_failing_companies(test_db):
    pipeline.run(fetch=feeds(RuntimeError("boom")), classify=no_llm)
    r = rows("SELECT kind, source, consecutive_failures FROM source_health WHERE kind = 'company'")
    assert r == [{"kind": "company", "source": "greenhouse:acme", "consecutive_failures": 1}]


# --- 12.4 keyed aggregators ---------------------------------------------------------------------------------------

def test_keyed_aggregators_without_keys_are_skipped_with_a_log_line(test_db, monkeypatch, capsys):
    from dataijob.pipeline import collect
    for n in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "CAREERJET_AFFID", "JOOBLE_KEY"):
        monkeypatch.setattr(config, n, None)
    monkeypatch.setattr(config, "JOOBLE_KEY", "present-in-test")              # key but no source built yet
    out = pipeline.run(fetch=feeds(ats.FetchResult("found", [])), classify=no_llm, aggregators_only=True)
    log = capsys.readouterr().out
    assert "aggregator adzuna skipped: no key (ADZUNA_APP_ID, ADZUNA_APP_KEY)" in log
    assert "aggregator careerjet skipped: no key (CAREERJET_AFFID)" in log
    assert "aggregator jooble skipped: key present, source not built yet" in log
    assert out["sources"]["adzuna"] == {"skipped_no_key": 1}
    assert collect.keyed_aggregator_status()["jooble"].startswith("skipped: key present")


# --- description backfill (2026-12-18) ----------------------------------------------------------------------------

def test_stored_job_without_description_is_backfilled_next_run(test_db, monkeypatch):
    with db.connect() as c:
        c.execute("INSERT INTO companies (name, ats, slug, status) VALUES ('Lago', 'workable', 'lago-1', 'active')")
        c.execute("""INSERT INTO jobs (source, external_url, company_name, title, content_policy, status, role)
                     VALUES ('workable:lago-1', 'https://apply.workable.com/j/DD2A36A571', 'Lago', 'Data Engineer',
                             'full', 'active', 'data_engineer')""")
    seen = {}
    def fake_detail(ats_name, slug, job, s=None):
        seen["args"] = (ats_name, slug, job.source_meta)
        job.description_html = "<p>Build pipelines.</p><script>x()</script>"
        job.apply_url = "https://apply.workable.com/lago-1/j/DD2A36A571/apply/"
        return job
    monkeypatch.setattr(ats, "fetch_detail", fake_detail)
    out = pipeline.run(fetch=feeds(ats.FetchResult("found", []), ats.FetchResult("found", [])), classify=no_llm)
    assert seen["args"] == ("workable", "lago-1", {"shortcode": "DD2A36A571"})
    assert rows("SELECT description FROM jobs WHERE source = 'workable:lago-1'")[0]["description"] == "<p>Build pipelines.</p>"
    assert out["totals"]["backfill_description"] == 1
    assert rows("SELECT apply_url FROM jobs WHERE source = 'workable:lago-1'")[0]["apply_url"].endswith("/apply/")  # 14.2


def test_backfill_keeps_half_the_detail_budget_when_new_jobs_exceed_it(test_db, monkeypatch):
    from dataijob.pipeline import collect
    from dataijob.sources.ats import detail
    monkeypatch.setattr(detail, "DETAIL_CAP_PER_RUN", 6)
    monkeypatch.setattr(ats, "DETAIL_CAP_PER_RUN", 6, raising=False)
    calls = {"new": 0, "backfill": 0}
    monkeypatch.setattr(collect, "_backfill_details", lambda stats, budget, s: calls.__setitem__("backfill", budget))
    def fake_detail(a, slug, job, s=None):
        calls["new"] += 1
        return job
    monkeypatch.setattr(ats, "fetch_detail", fake_detail)
    cands = [type("C", (), {"ats": "workable", "slug": "x", "raw": ats.RawJob("t", f"u/{i}", None, "", None, None)})()
             for i in range(10)]
    collect._details(cands, collect.RunStats())
    assert calls == {"new": 3, "backfill": 3}                 # half since 14.1 (a third before)


# --- 14.2 direct apply links ---------------------------------------------------------------------------------------

def test_known_job_takes_a_better_apply_link_but_keeps_its_own_when_source_gives_none(test_db):
    with db.connect() as c:
        c.execute("INSERT INTO companies (name, ats, slug, status) VALUES ('Acme', 'greenhouse', 'acme', 'active')")
        c.execute("""INSERT INTO jobs (source, external_url, apply_url, company_name, title, content_policy, status, role)
                     VALUES ('greenhouse:acme', 'https://acme.com/careers/1', 'https://acme.com/careers/1', 'Acme',
                             'Data Engineer', 'full', 'active', 'data_engineer'),
                            ('greenhouse:acme', 'https://acme.com/careers/2', 'https://form.example/2', 'Acme',
                             'Data Analyst', 'full', 'active', 'data_analyst')""")
    embed = "https://job-boards.greenhouse.io/embed/job_app?for=acme&token=1"
    j1 = job("Data Engineer", url="https://acme.com/careers/1"); j1.apply_url = embed
    j2 = job("Data Analyst", url="https://acme.com/careers/2"); j2.apply_url = None
    pipeline.run(fetch=feeds(ats.FetchResult("found", [j1, j2])), classify=no_llm)
    got = {r["title"]: r["apply_url"] for r in rows("SELECT title, apply_url FROM jobs WHERE source = 'greenhouse:acme'")}
    assert got == {"Data Engineer": embed, "Data Analyst": "https://form.example/2"}
