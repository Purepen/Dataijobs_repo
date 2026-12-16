"""greenhouse public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

import html

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join, _result


def greenhouse(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"))
    jobs = []
    for j in data.get("jobs", []):
        url = j.get("absolute_url") or ""
        offices = [o.get("location") or o.get("name") for o in j.get("offices") or []]
        jobs.append(RawJob(
            title=j.get("title") or "", url=url, apply_url=url,
            location_raw=_join((j.get("location") or {}).get("name"), *offices),
            description_html=html.unescape(j.get("content") or "") or None,   # Greenhouse sends escaped HTML
            posted_raw=j.get("first_published") or j.get("updated_at"),
            source_meta={"id": j.get("id"), "company_name": j.get("company_name")},
        ))
    return _result(jobs)
