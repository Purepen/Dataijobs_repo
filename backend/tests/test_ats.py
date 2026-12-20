"""ATS fetchers against responses captured live on 2026-12-15 (scripts/capture_ats_fixtures.py). PLAN 2.2.

Expected values in the specific asserts were read from the fixture files, not typed from memory.
"""
import json
from pathlib import Path

import pytest
import requests

from dataijob.core import dates
from dataijob.sources import ats

FIX = Path(__file__).parent / "fixtures" / "ats"


class Resp:
    def __init__(self, status, body: bytes, url=""):
        self.status_code, self.content, self.url = status, body, url
        self.text = body.decode("utf-8")

    def json(self):
        return json.loads(self.text)


class Stub:
    """Serves one fixture for URLs containing `match`; ConnectionError (like DNS failure) for everything else."""

    def __init__(self, routes: dict[str, tuple[int, bytes]]):
        self.routes, self.calls = routes, []

    def get(self, url, **kw):
        self.calls.append(url)
        for match, (status, body) in self.routes.items():
            if match in url:
                return Resp(status, body, url)
        raise requests.ConnectionError(f"no route for {url}")


def fixture(name):
    capture = json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))
    return capture["_capture"]["status"], json.dumps(capture["body"]).encode()


CASES = {  # ats -> (fixture, url fragment, slug)
    "greenhouse": ("greenhouse", "boards-api.greenhouse.io/v1/boards/databricks", "databricks"),
    "ashby": ("ashby", "api.ashbyhq.com/posting-api/job-board/openai", "openai"),
    "lever": ("lever", "api.lever.co/v0/postings/palantir", "palantir"),
    "workable": ("workable", "widget/accounts/huggingface", "huggingface"),
    "recruitee": ("recruitee", "bunq.recruitee.com", "bunq"),
    "smartrecruiters": ("smartrecruiters", "companies/Nexthink/postings", "Nexthink"),
}


@pytest.mark.parametrize("name", list(CASES) + ["personio"])
def test_each_ats_parses_its_real_fixture(name):
    if name == "personio":
        stub = Stub({"prewave.jobs.personio.de/xml": (200, (FIX / "personio.xml").read_bytes())})
        res = ats.fetch("personio", "prewave", stub)
    else:
        fx, frag, slug = CASES[name]
        stub = Stub({frag: fixture(fx)})
        res = ats.fetch(name, slug, stub)
    assert res.status == "found"
    assert len(res.jobs) >= 1
    for j in res.jobs:
        assert j.title.strip(), j
        assert j.url.startswith("https://"), j
        assert dates.parse(j.posted_raw) is not None, (name, j.posted_raw)   # every fixture job carries a real date


def _one(ats_name):
    fx, frag, slug = CASES[ats_name]
    return ats.fetch(ats_name, slug, Stub({frag: fixture(fx)})).jobs


def test_greenhouse_description_is_unescaped_html():
    j = _one("greenhouse")[0]
    assert j.description_html.startswith("<p>") and "&lt;p&gt;" not in j.description_html
    assert j.location_raw.startswith("Tokyo, Japan")


def test_ashby_workplace_type_beats_is_remote_and_compensation_kept():
    j = _one("ashby")[0]           # OpenAI fixture job 0: isRemote=True, workplaceType='Hybrid'
    assert j.source_meta["isRemote"] is True and j.source_meta["workplaceType"] == "Hybrid"
    assert j.remote_hint == "hybrid"
    assert j.country_hints == ["United States"]
    assert j.compensation_raw and "compensationTiers" in j.compensation_raw
    assert j.apply_url.endswith("/application")


def test_lever_epoch_ms_date_and_country_code():
    j = _one("lever")[0]
    assert j.posted_raw == 1786469891368
    assert dates.parse(j.posted_raw).startswith("2026-08-11T17:38:11")
    assert j.country_hints == ["SG"] and j.remote_hint == "hybrid"
    assert "<h3>" in j.description_html                       # lists rendered into the description


def test_workable_and_smartrecruiters_lists_have_no_description():
    assert all(j.description_html is None for j in _one("workable"))
    sr = _one("smartrecruiters")
    assert all(j.description_html is None for j in sr)
    assert sr[0].country_hints == ["IN"] and sr[0].remote_hint == "hybrid"
    assert sr[0].source_meta["ref"].startswith("https://api.smartrecruiters.com/")


def test_recruitee_structured_salary_and_hybrid():
    j = _one("recruitee")[0]
    assert set(j.compensation_raw) == {"min", "max", "period", "currency"}
    assert j.remote_hint == "hybrid" and j.country_hints == ["FR"]


# --- "no such board" responses, captured from real unknown slugs -----------------------------------------------------

@pytest.mark.parametrize("ats_name,fx,frag", [
    ("greenhouse", "greenhouse_unknown", "boards-api.greenhouse.io"),        # 404
    ("ashby", "ashby_unknown", "api.ashbyhq.com"),                           # 404
    ("smartrecruiters", "smartrecruiters_unknown", "api.smartrecruiters.com"),  # 200 + totalFound 0
])
def test_unknown_boards_are_not_found(ats_name, fx, frag):
    assert ats.fetch(ats_name, "dataijob-no-such-company-x7", Stub({frag: fixture(fx)})).status == "not_found"


def test_personio_with_no_host_is_not_found():
    assert ats.fetch("personio", "ottonova", Stub({})).status == "not_found"


def test_server_errors_raise_fetch_error_not_empty(monkeypatch):
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)
    stub = Stub({"boards-api.greenhouse.io": (503, b"busy")})
    with pytest.raises(ats.FetchError):
        ats.fetch("greenhouse", "databricks", stub)
    assert len(stub.calls) == ats.RETRIES


# --- 2.3 detail endpoints --------------------------------------------------------------------------------------------

def test_workable_detail_fills_description():
    job = next(j for j in _one("workable") if j.source_meta["shortcode"] == "81B46579FE")
    stub = Stub({"api/v2/accounts/huggingface/jobs/81B46579FE": fixture("workable_detail")})
    job = ats.fetch_detail("workable", "huggingface", job, stub)
    assert len(job.description_html) > 200


def test_smartrecruiters_detail_fills_description_and_canonical_urls():
    job = next(j for j in _one("smartrecruiters") if j.source_meta["id"] == "744000167132772")
    stub = Stub({"postings/744000167132772": fixture("smartrecruiters_detail")})
    job = ats.fetch_detail("smartrecruiters", "Nexthink", job, stub)
    assert len(job.description_html) > 200 and "<h3>" in job.description_html
    assert job.url.startswith("https://jobs.smartrecruiters.com/Nexthink/744000167132772-")
    assert job.apply_url and job.apply_url.endswith("?oga=true")


def test_detail_of_a_closed_job_leaves_it_unchanged():
    job = _one("workable")[0]
    job = ats.fetch_detail("workable", "huggingface", job, Stub({"api/v2": (404, b"{}")}))
    assert job.description_html is None


# --- 2.4 Teamtailor (public RSS) -------------------------------------------------------------------------------------

def test_teamtailor_rss_fixture():
    stub = Stub({"career.teamtailor.com/jobs.rss": (200, (FIX / "teamtailor.xml").read_bytes())})
    res = ats.fetch("teamtailor", "career", stub)
    assert res.status == "found" and len(res.jobs) >= 1
    for j in res.jobs:
        assert j.title and j.url.startswith("https://")
        assert dates.parse(j.posted_raw) is not None
        assert j.description_html and len(j.description_html) > 200 and "&lt;" not in j.description_html[:50]


def test_teamtailor_unknown_is_not_found():
    stub = Stub({"teamtailor.com": (404, b"<html></html>")})
    assert ats.fetch("teamtailor", "dataijob-no-such-company-x7", stub).status == "not_found"


def test_teamtailor_second_customer_custom_domain():
    stub = Stub({"tibber.teamtailor.com/jobs.rss": (200, (FIX / "teamtailor_tibber.xml").read_bytes())})
    res = ats.fetch("teamtailor", "tibber", stub)
    assert res.status == "found" and len(res.jobs) >= 1
    assert all(j.url.startswith("https://jobs.tibber.com/jobs/") for j in res.jobs)   # links point at the custom domain
    assert all(j.remote_hint in ("remote", "hybrid", "onsite", None) for j in res.jobs)



def test_429_waits_and_retries_then_succeeds(monkeypatch):
    waits = []
    monkeypatch.setattr(ats.time, "sleep", lambda s: waits.append(s))

    class R429:
        status_code, headers = 429, {"Retry-After": "2"}

    seq = [R429(), R429(), Resp(200, b'{"jobs": []}')]

    class S:
        def get(self, url, **kw):
            return seq.pop(0)
    assert ats.fetch("greenhouse", "x", S()).status == "empty"
    assert waits == [2.0, 2.0]


def test_endless_429_gives_fetch_error_not_empty(monkeypatch):
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)

    class R429:
        status_code, headers = 429, {}

    class S:
        calls = 0
        def get(self, url, **kw):
            S.calls += 1
            return R429()
    with pytest.raises(ats.FetchError):
        ats.fetch("greenhouse", "x", S())
    assert S.calls == ats.RETRIES_429 + ats.RETRIES


class _DnsFailThenOK:
    """Raises a urllib3-style NameResolutionError `fails` times, then serves `resp`."""
    def __init__(self, fails, resp):
        self.fails, self.resp, self.calls = fails, resp, 0

    def get(self, url, **kw):
        self.calls += 1
        if self.calls <= self.fails:
            raise requests.ConnectionError("HTTPSConnectionPool(host='x.teamtailor.com', port=443): Max retries exceeded "
                                           "(Caused by NameResolutionError(\"Failed to resolve 'x.teamtailor.com' "
                                           "([Errno 11002] getaddrinfo failed)\"))")
        return self.resp


def test_temporary_dns_failure_is_retried_not_reported(monkeypatch):
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)
    s = _DnsFailThenOK(2, Resp(200, (FIX / "teamtailor.xml").read_bytes()))
    assert ats.fetch("teamtailor", "career", s).status == "found" and s.calls == 3


def test_personio_dns_hiccup_is_not_a_false_not_found(monkeypatch):
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)
    xml = (FIX / "personio.xml").read_bytes()
    s = _DnsFailThenOK(1, Resp(200, xml))
    assert ats.fetch("personio", "prewave", s).status == "found"


def test_persistent_dns_failure_still_ends(monkeypatch):
    monkeypatch.setattr(ats.time, "sleep", lambda s: None)
    s = _DnsFailThenOK(99, None)
    with pytest.raises(ats.FetchError):
        ats.fetch("teamtailor", "career", s)
    assert ats.fetch("personio", "ottonova", _DnsFailThenOK(99, None)).status == "not_found"   # only after retries



def test_greenhouse_company_hosted_board_applies_on_the_embed_form():   # PLAN 14.2
    from dataijob.sources.ats.greenhouse import apply_link
    jobs = _one("greenhouse")
    for j in jobs:
        host = j.url.split("/")[2]
        if host.endswith("greenhouse.io"):
            assert j.apply_url == j.url
        else:
            assert j.apply_url == f"https://job-boards.greenhouse.io/embed/job_app?for=databricks&token={j.source_meta['id']}"
    assert apply_link("x", 1, "https://job-boards.greenhouse.io/x/jobs/1") == "https://job-boards.greenhouse.io/x/jobs/1"
    assert apply_link("x", None, "https://x.com/j") == "https://x.com/j"
