"""Himalayas remote-jobs API (terms reviewed 2026-12-17: allowed on our own site with a visible credit and link to the
Himalayas job; never passed on to other boards / Google Jobs; remove expired jobs; <= 60 requests/min without a key).
The feed holds ~124k jobs (totalCount, 2026-12-17); each run takes the newest TARGET_JOBS via cursor paging (20 per page),
which the API notes call "the preferred way to page through the feed"."""
from __future__ import annotations

import time

from ..http import _get, _json
from ..types import FetchResult, RawJob

URL = "https://himalayas.app/jobs/api"
PAGE_SIZE = 20                  # the API caps limit at 20 (asked for 100, it echoed "limit": 20 — 2026-12-17)
TARGET_JOBS = 2000              # newest jobs per run
MAX_PAGES = 120                 # hard stop on requests per run
PAGE_GAP_S = 1.1                # stays under 60 requests/minute


def himalayas(s) -> FetchResult:
    jobs, cursor = [], None
    for page in range(MAX_PAGES):
        if len(jobs) >= TARGET_JOBS:
            break
        url = f"{URL}?limit={PAGE_SIZE}" + (f"&cursor={cursor}" if cursor else "")
        data = _json(_get(s, url))
        for j in data.get("jobs", []):
            restrictions = [str(x) for x in (j.get("locationRestrictions") or [])]
            jobs.append(RawJob(
                title=(j.get("title") or "").strip(), url=j.get("guid") or j.get("applicationLink") or "",
                apply_url=j.get("applicationLink") or j.get("guid"),
                location_raw="Remote: " + (", ".join(restrictions) if restrictions else "Anywhere"),
                description_html=j.get("description") or j.get("excerpt") or None,
                posted_raw=j.get("pubDate"),
                country_hints=restrictions, remote_hint="remote",
                company=(j.get("companyName") or "").strip() or None,
                expires_raw=j.get("expiryDate"),
                source_meta={"guid": j.get("guid"), "companySlug": j.get("companySlug")},
            ))
        if page == 0 and data.get("limit") not in (None, PAGE_SIZE):
            # page size changed at the source: still correct (cursor paging), but say so instead of silently shrinking
            print(f"himalayas: API page size is now {data.get('limit')} (code assumes {PAGE_SIZE})", flush=True)
        cursor = data.get("nextCursor")
        if not cursor or not data.get("jobs"):
            break
        if page < MAX_PAGES - 1:
            time.sleep(PAGE_GAP_S)
    return FetchResult("found" if jobs else "empty", jobs)
