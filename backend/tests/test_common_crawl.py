"""Slug extraction from Common Crawl URLs (PLAN 7.1)."""
import pytest

from dataijob.discovery.common_crawl import _ranges, extract


@pytest.mark.parametrize("host,path,expected", [
    ("boards.greenhouse.io", "/databricks/jobs/123", ("greenhouse", "databricks")),
    ("job-boards.greenhouse.io", "/anthropic", ("greenhouse", "anthropic")),
    ("jobs.lever.co", "/palantir/6ed76ce8", ("lever", "palantir")),
    ("jobs.eu.lever.co", "/acme", ("lever_eu", "acme")),
    ("jobs.ashbyhq.com", "/OpenAI/8fb1615c", ("ashby", "openai")),
    ("apply.workable.com", "/huggingface/j/81B46579FE", ("workable", "huggingface")),
    ("jobs.smartrecruiters.com", "/Nexthink/744000167132772", ("smartrecruiters", "Nexthink")),
    ("bunq.recruitee.com", "/o/branch-manager", ("recruitee", "bunq")),
    ("prewave.jobs.personio.de", "/job/1968836", ("personio", "prewave")),
    ("tibber.teamtailor.com", "/jobs", ("teamtailor", "tibber")),
])
def test_extract(host, path, expected):
    assert extract(host, path) == expected


@pytest.mark.parametrize("host,path", [
    ("boards.greenhouse.io", "/"), ("boards.greenhouse.io", "/embed/job_board"), ("jobs.lever.co", "/robots.txt"),
    ("www.teamtailor.com", "/"), ("api.lever.co", "/v0/postings/x"), ("example.com", "/acme"),
])
def test_non_boards_are_ignored(host, path):
    assert extract(host, path) is None


def test_surt_ranges_cover_hosts():
    keys = ["io,greenhouse,boards)/acme", "co,lever,jobs)/palantir", "com,teamtailor,tibber)/jobs",
            "de,personio,jobs,prewave)/job/1"]
    rng = _ranges()
    assert all(any(lo <= k < hi for lo, hi in rng) for k in keys)
    assert not any(lo <= "io,greenhousex,a)/" < hi for lo, hi in rng)
