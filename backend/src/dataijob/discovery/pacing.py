"""Politeness for probing: per-host concurrency, minimum gaps, thread-local sessions, keep-awake."""
from __future__ import annotations

import sys
import threading
import time

from ..sources import ats


HOST_CONCURRENCY = 5               # per ATS host; 3 left ~20 candidates/min on a 1-1.5 s per request network

ORDERS = {
    # startups (YC) are mostly on Ashby / Greenhouse / Lever; enterprise ATS last
    # Workable is left out: it rate-limits bursts (HTTP 429 with Retry-After: 0, 2026-12-16) and guessing ~3 slugs
    # for each of 4,409 YC startups would be ~13,000 requests at 1/s. Workable boards come from Common Crawl (7.1).
    "default": ["ashby", "greenhouse", "lever", "recruitee", "teamtailor", "personio", "smartrecruiters", "lever_eu"],
    # job_search's order (plus Teamtailor, which it did not probe) -- used to check reproduction of the seed (6.1)
    "jobsearch": ["greenhouse", "ashby", "lever", "lever_eu", "workable", "recruitee", "personio", "smartrecruiters",
                  "teamtailor"],
}

_sem = {a: threading.Semaphore(HOST_CONCURRENCY) for a in ORDERS["jobsearch"]}

_sem = {**_sem, "workable": threading.Semaphore(1),  # Workable rate-limits hard (30 x HTTP 429 in the first seed run)
        "teamtailor": threading.Semaphore(2),
        "personio": threading.Semaphore(2),
        "recruitee": threading.Semaphore(2)}         # 44 connection drops at 5 (Common Crawl chunk 2, 2026-12-17)          # Personio refused connections at 5 (Common Crawl run, 2026-12-17)

MIN_GAP_S = {"workable": 4.0, "teamtailor": 0.15, "personio": 0.25, "recruitee": 0.15}    # minimum seconds between requests to these hosts

_last: dict[str, float] = {}

_gap_lock = threading.Lock()

def _pace(a: str) -> None:
    gap = MIN_GAP_S.get(a)
    if not gap:
        return
    with _gap_lock:
        wait = _last.get(a, 0) + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[a] = time.monotonic()

_local = threading.local()

def _session():
    if not hasattr(_local, "s"):
        _local.s = ats.session()
    return _local.s

def keep_awake() -> None:
    """Windows only: ask the OS not to idle-sleep while THIS process runs (released automatically when it exits;
    the user's power settings are not changed). The YC run stalled for 3 h when the PC slept at 16:00 UTC, 2026-12-16."""
    if sys.platform == "win32":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
