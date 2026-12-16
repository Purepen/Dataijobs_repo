"""lever public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

import html

from ..http import _get, _json
from ..types import FetchError, FetchResult, RawJob
from ._common import _join, _result, _workplace


def _lever(host: str, slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://{host}/v0/postings/{slug}?mode=json"))
    if not isinstance(data, list):
        raise FetchError(f"lever {slug}: expected a list, got {type(data).__name__}")
    jobs = []
    for j in data:
        cat = j.get("categories") or {}
        parts = [j.get("description") or ""]
        for lst in j.get("lists") or []:
            parts.append(f"<h3>{html.escape(lst.get('text') or '')}</h3><ul>{lst.get('content') or ''}</ul>")
        parts.append(j.get("additional") or "")
        desc = "\n".join(p for p in parts if p.strip())
        jobs.append(RawJob(
            title=j.get("text") or "", url=j.get("hostedUrl") or "", apply_url=j.get("applyUrl"),
            location_raw=_join(cat.get("location"), *(cat.get("allLocations") or [])),
            description_html=desc or None,
            posted_raw=j.get("createdAt"),                      # epoch milliseconds
            country_hints=[j["country"]] if j.get("country") else [],
            remote_hint=_workplace(j.get("workplaceType")),
            compensation_raw=j.get("salaryRange"),              # absent in the fixture; mapped in 2.5 if seen
            source_meta={"id": j.get("id"), "commitment": cat.get("commitment"), "team": cat.get("team")},
        ))
    return _result(jobs)

def lever(slug: str, s) -> FetchResult:
    return _lever("api.lever.co", slug, s)

def lever_eu(slug: str, s) -> FetchResult:
    return _lever("api.eu.lever.co", slug, s)
