"""greenhouse public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

import html
from urllib.parse import urlsplit

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join, _result


def apply_link(slug: str, job_id, absolute_url: str) -> str:
    """PLAN 14.2: the most direct application page. A board hosted on Greenhouse already shows the form, so its
    own link stays. A company-hosted board's link is the company's careers page, which only wraps Greenhouse's
    embedded form; Greenhouse's own job link redirects back there too. The embed URL opens the form itself
    (checked live 2026-12-20 on 5 boards, incl. Stripe and Databricks: 200, no redirect, form present)."""
    host = urlsplit(absolute_url).hostname or ""
    if not job_id or not host or host == "greenhouse.io" or host.endswith(".greenhouse.io"):
        return absolute_url
    return f"https://job-boards.greenhouse.io/embed/job_app?for={slug}&token={job_id}"


def greenhouse(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"))
    jobs = []
    for j in data.get("jobs", []):
        url = j.get("absolute_url") or ""
        offices = [o.get("location") or o.get("name") for o in j.get("offices") or []]
        jobs.append(RawJob(
            title=j.get("title") or "", url=url, apply_url=apply_link(slug, j.get("id"), url),
            location_raw=_join((j.get("location") or {}).get("name"), *offices),
            description_html=html.unescape(j.get("content") or "") or None,   # Greenhouse sends escaped HTML
            posted_raw=j.get("first_published") or j.get("updated_at"),
            source_meta={"id": j.get("id"), "company_name": j.get("company_name")},
        ))
    return _result(jobs)
