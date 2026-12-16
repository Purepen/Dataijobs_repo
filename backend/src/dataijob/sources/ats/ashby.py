"""ashby public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join, _result, _workplace


def ashby(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"))
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        secondary = [x.get("location") for x in j.get("secondaryLocations") or []]
        country = (((j.get("address") or {}).get("postalAddress")) or {}).get("addressCountry")
        # workplaceType is the specific statement; isRemote alone only when workplaceType is absent
        # (OpenAI fixture: isRemote=True with workplaceType='Hybrid').
        remote = _workplace(j.get("workplaceType")) or ("remote" if j.get("isRemote") else None)
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("jobUrl") or "", apply_url=j.get("applyUrl"),
            location_raw=_join(j.get("location"), *secondary),
            description_html=j.get("descriptionHtml") or None,
            posted_raw=j.get("publishedAt"),
            country_hints=[country] if country else [],
            remote_hint=remote,
            compensation_raw=j.get("compensation"),
            source_meta={"id": j.get("id"), "employmentType": j.get("employmentType"),
                         "isRemote": j.get("isRemote"), "workplaceType": j.get("workplaceType")},
        ))
    return _result(jobs)
