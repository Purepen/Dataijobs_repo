"""Company ATS job feeds (ported from job_search/sources/probe_sources.py, PLAN 2.1).

Every field name below was read from a response captured on 2026-12-15 (tests/fixtures/ats/), not typed from memory.

Contract
  fetch(ats, slug) -> FetchResult(status, jobs)
    status "found"     board exists and has jobs
           "empty"     board exists, 0 jobs
           "not_found" the ATS says there is no such board (404, or SmartRecruiters' 200 + 0 jobs, or no Personio host)
  raises FetchError for anything else (timeouts, 429/5xx, unparseable bodies). The pipeline must treat FetchError as
  "unknown", never as "all jobs closed" (D12).
"""
from __future__ import annotations

import time  # noqa: F401  (kept: tests patch ats.time.sleep)

from ..http import MAX_RETRY_AFTER_S, RETRIES, RETRIES_429, TIMEOUT_S, _get, _json, session  # noqa: F401
from ..types import FetchError, FetchResult, RawJob, _NotFound  # noqa: F401
from ._common import _join, _result, _workplace  # noqa: F401
from .ashby import ashby
from .detail import DETAIL_CAP_PER_RUN, NEEDS_DETAIL, fetch_detail  # noqa: F401
from .greenhouse import greenhouse
from .lever import lever, lever_eu
from .personio import personio
from .recruitee import recruitee
from .smartrecruiters import SMARTRECRUITERS_MAX, smartrecruiters  # noqa: F401
from .teamtailor import TT_NS, teamtailor  # noqa: F401
from .workable import workable


FETCHERS = {"greenhouse": greenhouse, "ashby": ashby, "lever": lever, "lever_eu": lever_eu, "workable": workable,
            "recruitee": recruitee, "personio": personio, "smartrecruiters": smartrecruiters, "teamtailor": teamtailor}

def fetch(ats: str, slug: str, s=None) -> FetchResult:
    if ats not in FETCHERS:
        raise ValueError(f"unknown ATS {ats!r}")
    try:
        return FETCHERS[ats](slug, s or session())
    except _NotFound:
        return FetchResult("not_found", [])
