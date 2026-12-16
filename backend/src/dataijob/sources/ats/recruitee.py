"""recruitee public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join, _result


def recruitee(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://{slug}.recruitee.com/api/offers/"))
    jobs = []
    for j in data.get("offers", []):
        remote = "remote" if j.get("remote") else "hybrid" if j.get("hybrid") else "onsite" if j.get("on_site") else None
        desc = "\n".join(p for p in [j.get("description") or "", j.get("requirements") or ""] if p.strip())
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("careers_url") or "", apply_url=j.get("careers_apply_url"),
            location_raw=_join(j.get("location"), *[l.get("name") for l in j.get("locations") or []]),
            description_html=desc or None,
            posted_raw=j.get("published_at") or j.get("created_at"),
            country_hints=[j["country_code"]] if j.get("country_code") else [],
            remote_hint=remote,
            compensation_raw=j.get("salary"),
            source_meta={"id": j.get("id"), "experience_code": j.get("experience_code"),
                         "employment_type_code": j.get("employment_type_code")},
        ))
    return _result(jobs)
