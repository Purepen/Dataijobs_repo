"""Public API contract (PLAN 9.1, 9.3) against the separate test database dataijob_test; production is untouched."""
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from dataijob.api.app import app
from dataijob.core import config, db

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="needs the local Postgres")
TEST_URL = (config.DATABASE_URL or "").rsplit("/", 1)[0] + "/dataijob_test"
T0 = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)

# (title, company, role, seniority, regions, countries, remote, salary_max, listed_at offset in hours | None, status)
JOBS = [
    ("Senior Data Engineer", "Acme AI", "data_engineer", "senior", ["uk_eu"], ["DE"], "hybrid", 90000, 10, "active"),
    ("Data Scientist", "Acme AI", "data_scientist", "mid", ["us_ca"], ["US"], "onsite", 150000, 9, "active"),
    ("ML Engineer, Ranking", "Globex", "ml_engineer", "mid", ["remote_worldwide"], [], "remote", None, 8, "active"),
    ("Analytics Engineer", "Globex", "bi_analytics_engineer", "junior", ["india"], ["IN"], "onsite", 30000, 8,
     "active"),
    ("Head of Data", "Initech", "data_ai_leadership", "lead_plus", ["uk_eu", "us_ca"], ["GB", "US"], "remote",
     200000, 7, "active"),
    ("LLM Engineer", "Initech", "ai_llm_engineer", "senior", ["apac"], ["SG"], "hybrid", None, None, "active"),
    ("Data Analyst", "Umbrella", "data_analyst", "junior", ["africa"], ["NG"], "onsite", None, None, "active"),
    ("Old Data Engineer", "Umbrella", "data_engineer", "senior", ["uk_eu"], ["DE"], "hybrid", 95000, 11, "expired"),
]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", TEST_URL)
    db.migrate()
    with db.connect() as c:
        c.execute("TRUNCATE jobs, companies, runs, llm_cache, llm_usage, sources RESTART IDENTITY CASCADE")
        for i, (t, co, role, sen, reg, cty, rem, smax, off, st) in enumerate(JOBS):
            c.execute("""INSERT INTO jobs (source, external_url, company_name, title, description, content_policy,
                                           regions, countries, remote_type, salary_max, salary_currency,
                                           salary_period, role, seniority, listed_at, status, expired_at)
                         VALUES ('greenhouse:x', %s, %s, %s, %s, 'full', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                      (f"u/{i}", co, t, f"<p>{t} building pipelines with Spark</p>", reg, cty, rem, smax,
                       "EUR" if smax else None, "year" if smax else None, role, sen,
                       T0 + timedelta(hours=off) if off is not None else None, st,
                       T0 if st == "expired" else None))
        c.execute("INSERT INTO runs (trigger, started, finished) VALUES ('manual', %s, %s)", (T0, T0 + timedelta(hours=1)))
        c.execute("INSERT INTO runs (trigger, started, finished, error) VALUES ('manual', %s, %s, 'boom')",
                  (T0 + timedelta(hours=2), T0 + timedelta(hours=3)))
    yield TestClient(app)
    with db.connect() as c:
        assert c.execute("SELECT current_database() AS d").fetchone()["d"] == "dataijob_test"


def titles(resp):
    assert resp.status_code == 200, resp.text
    return [j["title"] for j in resp.json()["jobs"]]


def test_order_is_listed_at_desc_nulls_last_and_expired_never_listed(client):
    got = titles(client.get("/jobs"))
    assert "Old Data Engineer" not in got
    assert got[:5] == ["Senior Data Engineer", "Data Scientist", "Analytics Engineer", "ML Engineer, Ranking",
                       "Head of Data"]                       # ties on listed_at broken by id DESC
    assert set(got[5:]) == {"LLM Engineer", "Data Analyst"} and got[5:] == ["Data Analyst", "LLM Engineer"]


@pytest.mark.parametrize("params, expected", [
    ({"q": "analytics"}, {"Analytics Engineer"}),
    ({"role": "data_engineer"}, {"Senior Data Engineer"}),
    ({"seniority": "junior"}, {"Analytics Engineer", "Data Analyst"}),
    ({"region": "us_ca"}, {"Data Scientist", "Head of Data"}),
    ({"country": "gb"}, {"Head of Data"}),
    ({"remote": "remote"}, {"ML Engineer, Ranking", "Head of Data"}),
    ({"salary_min": 100000}, {"Data Scientist", "Head of Data"}),
    ({"company": "glob"}, {"ML Engineer, Ranking", "Analytics Engineer"}),
    ({"role": "data_engineer", "region": "us_ca"}, set()),
])
def test_every_filter_narrows(client, params, expected):
    everything = set(titles(client.get("/jobs")))
    got = set(titles(client.get("/jobs", params=params)))
    assert got == expected and got < everything


@pytest.mark.parametrize("params", [{"role": "wizard"}, {"region": "mars"}, {"remote": "maybe"}, {"country": "GBR"},
                                    {"limit": 0}, {"limit": 51}, {"cursor": "not-a-cursor"}])
def test_bad_parameters_are_rejected(client, params):
    assert client.get("/jobs", params=params).status_code in (400, 422)


def test_cursor_pages_through_everything_once_including_the_null_tail(client):
    seen, cursor = [], None
    for _ in range(10):
        r = client.get("/jobs", params={"limit": 2, **({"cursor": cursor} if cursor else {})}).json()
        seen += [j["title"] for j in r["jobs"]]
        cursor = r["next_cursor"]
        if not cursor:
            break
    assert seen == titles(client.get("/jobs", params={"limit": 50}))
    assert len(seen) == len(set(seen)) == 7


def test_expired_detail_is_200_with_status_expired(client):
    jobs = {j["title"]: j["id"] for j in client.get("/jobs").json()["jobs"]}
    with db.connect() as c:
        old = c.execute("SELECT id FROM jobs WHERE status = 'expired'").fetchone()["id"]
    r = client.get(f"/jobs/{old}")
    assert r.status_code == 200 and r.json()["status"] == "expired" and r.json()["expired_at"]
    live = client.get(f"/jobs/{jobs['Data Scientist']}").json()
    assert live["status"] == "active" and live["description"] and live["apply_url"] == live["source_url"]
    assert live["salary"] == {"min": None, "max": 150000, "currency": "EUR", "period": "year"}
    assert client.get("/jobs/999999").status_code == 404


def test_meta_reports_last_successful_run_and_active_count(client):
    m = client.get("/meta").json()
    assert m["active_jobs"] == 7
    assert m["last_run_finished_at"] == (T0 + timedelta(hours=1)).isoformat()   # the later run had an error


def test_facets_count_active_jobs_and_list_every_taxonomy_value(client):
    f = client.get("/facets").json()
    roles = {x["key"]: x["count"] for x in f["role"]}
    assert roles["data_engineer"] == 1 and roles["research_scientist"] == 0 and len(roles) == 10
    assert {x["key"]: x["count"] for x in f["region"]}["us_ca"] == 2
    assert f["country"][0] == {"key": "US", "count": 2}


def test_since_has_salary_and_total(client):
    since = (T0 + timedelta(hours=9)).isoformat()
    assert set(titles(client.get("/jobs", params={"since": since}))) == {"Senior Data Engineer", "Data Scientist"}
    assert set(titles(client.get("/jobs", params={"has_salary": "true"}))) == {
        "Senior Data Engineer", "Data Scientist", "Analytics Engineer", "Head of Data"}
    assert client.get("/jobs", params={"since": "2026-12-01T00:00:00"}).status_code == 422   # no timezone
    r = client.get("/jobs", params={"limit": 2}).json()
    assert r["total"] == 7 and len(r["jobs"]) == 2
    nxt = client.get("/jobs", params={"limit": 2, "cursor": r["next_cursor"]}).json()
    assert nxt["total"] == 7                                       # the whole result, not what is left


def test_list_carries_a_card_summary(client):
    j = client.get("/jobs").json()["jobs"][0]
    assert j["summary"] == "Senior Data Engineer building pipelines with Spark" and "description" not in j


def test_companies_lists_only_active_jobs_a_to_z(client):
    got = client.get("/companies").json()["companies"]
    assert got == [{"name": "Acme AI", "jobs": 2}, {"name": "Globex", "jobs": 2}, {"name": "Initech", "jobs": 2},
                   {"name": "Umbrella", "jobs": 1}]                # Umbrella's expired job is not counted


def test_api_role_cannot_write(client):
    with psycopg.connect(TEST_URL, autocommit=True) as c:
        c.execute("SET ROLE dataijob_read")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("UPDATE jobs SET title = 'x'")


def test_summary_keeps_paragraphs_apart_and_starts_at_the_role():
    from dataijob.api.app import _summary
    assert _summary("<p>Join the largest company!</p><p>The work is fun.</p>") == \
        "Join the largest company! The work is fun."
    assert _summary("<p>About Acme. We sell.</p><h3>About the role</h3><p>Build pipelines.</p>") == \
        "About the role Build pipelines."
    assert _summary(None) is None


def test_landings_only_list_combinations_with_active_jobs(client):
    got = client.get("/landings").json()
    assert {r["role"]: r["jobs"] for r in got["role"]}["data_engineer"] == 1          # the expired one is not counted
    assert {"role": "data_ai_leadership", "region": "us_ca", "jobs": 1} in got["role_region"]
    assert {"role": "data_engineer", "country": "DE", "jobs": 1} in got["role_country"]
    assert {r["role"] for r in got["remote_role"]} == {"ml_engineer", "data_ai_leadership"}
    assert not any(r["role"] == "research_scientist" for r in got["role"])            # no jobs -> no page


def test_sitemap_jobs_lists_every_active_job_once_and_pages(client):
    r = client.get("/sitemap-jobs").json()
    assert r["total"] == 7 and len(r["jobs"]) == 7 and len({j["id"] for j in r["jobs"]}) == 7
    assert "Old Data Engineer" not in [j["title"] for j in r["jobs"]]
    p1 = client.get("/sitemap-jobs", params={"size": 4}).json()["jobs"]
    p2 = client.get("/sitemap-jobs", params={"size": 4, "page": 2}).json()["jobs"]
    assert len(p1) == 4 and len(p2) == 3 and not {j["id"] for j in p1} & {j["id"] for j in p2}


def test_logo_id_and_logo_bytes(client):
    import io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (32, 32), (1, 2, 3)).save(buf, "PNG")
    with db.connect() as c:
        c.execute("INSERT INTO companies (name, ats, slug, status) VALUES ('Acme AI', 'greenhouse', 'acme', 'active')")
        cid = c.execute("SELECT id FROM companies WHERE slug = 'acme'").fetchone()["id"]
        c.execute("UPDATE jobs SET company_id = %s WHERE company_name = 'Acme AI'", (cid,))
        c.execute("INSERT INTO company_logos (company_id, status, source, content_type, image, width, height) "
                  "VALUES (%s, 'ok', 'board', 'image/png', %s, 32, 32)", (cid, buf.getvalue()))
    jobs = {j["company"]: j["logo_id"] for j in client.get("/jobs").json()["jobs"]}
    assert jobs["Acme AI"] == cid and jobs["Globex"] is None
    r = client.get(f"/logos/{cid}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content == buf.getvalue()
    assert client.get("/logos/999999").status_code == 404
