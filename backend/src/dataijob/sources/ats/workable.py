"""workable public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

from ..http import _get, _json
from ..types import FetchResult, RawJob
from ._common import _join, _result


def workable(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://apply.workable.com/api/v1/widget/accounts/{slug}"))
    jobs = []
    for j in data.get("jobs", []):
        locs = j.get("locations") or []
        loc_text = [_join(l.get("city"), l.get("region"), l.get("country")).replace(" | ", ", ") for l in locs
                    if not l.get("hidden")] or [_join(j.get("city"), j.get("state"), j.get("country")).replace(" | ", ", ")]
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("url") or j.get("shortlink") or "",
            apply_url=j.get("application_url"),
            location_raw=_join(*loc_text),
            description_html=None,                              # list endpoint has none (Finding 5); see 2.3
            posted_raw=j.get("published_on") or j.get("created_at"),
            country_hints=[l["countryCode"] for l in locs if l.get("countryCode")],
            remote_hint="remote" if j.get("telecommuting") else None,
            source_meta={"shortcode": j.get("shortcode"), "employment_type": j.get("employment_type")},
        ))
    return _result(jobs)
