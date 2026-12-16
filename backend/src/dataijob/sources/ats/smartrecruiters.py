"""smartrecruiters public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join


SMARTRECRUITERS_MAX = 2000      # safety cap on pagination for very large employers

def smartrecruiters(slug: str, s) -> FetchResult:
    jobs, offset, total = [], 0, None
    while offset < SMARTRECRUITERS_MAX:
        data = _json(_get(s, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={offset}"))
        total = data.get("totalFound", 0)
        for j in data.get("content", []):
            loc = j.get("location") or {}
            remote = "remote" if loc.get("remote") else "hybrid" if loc.get("hybrid") else None
            jobs.append(RawJob(
                title=(j.get("name") or "").strip(),
                url=f"https://jobs.smartrecruiters.com/{slug}/{j.get('id', '')}",   # verified 200 on 2026-12-15
                apply_url=None,                                 # only the detail endpoint has applyUrl (2.3)
                location_raw=_join(loc.get("city"), loc.get("region"), loc.get("country")),
                description_html=None,                          # list endpoint has none; detail via j["ref"] (2.3)
                posted_raw=j.get("releasedDate"),
                country_hints=[loc["country"].upper()] if loc.get("country") else [],
                remote_hint=remote,
                source_meta={"id": j.get("id"), "ref": j.get("ref"),
                             "experienceLevel": (j.get("experienceLevel") or {}).get("id")},
            ))
        offset += 100
        if offset >= total:
            break
    # SmartRecruiters answers 200 + totalFound 0 for companies that do not exist (fixture smartrecruiters_unknown)
    return FetchResult("found", jobs) if jobs else FetchResult("not_found", [])
