"""Probe candidate companies for a live ATS board (PLAN 6.1–6.2), generalising job_search's probe_sources.probe.

Per candidate: slug variants from the name, the website domain and any hints, tried on each ATS in order; the first
board WITH jobs wins, else the first empty board. Each finished candidate is written to `discovery_state` at once, so
an interrupted run resumes (rows with status 'error' are retried). Politeness: at most HOST_CONCURRENCY requests in
flight per ATS host; thread-local HTTP sessions.

Run: uv run python -m dataijob.discovery.probe --source seed|yc [--limit N] [--order default|jobsearch]
"""
from __future__ import annotations

import argparse
import ast
import json
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from xml.etree import ElementTree as ET

from psycopg.types.json import Jsonb

from .. import config, db
from ..classify_rules import AMBIGUOUS, YES, classify
from ..sources import ats
from .verify import registrable, verify

HOST_CONCURRENCY = 5               # per ATS host; 3 left ~20 candidates/min on a 1-1.5 s per request network
WORKERS = 48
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
        "personio": threading.Semaphore(2)}          # Personio refused connections at 5 (Common Crawl run, 2026-12-17)
MIN_GAP_S = {"workable": 1.0, "teamtailor": 0.15, "personio": 0.25}    # minimum seconds between requests to these hosts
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
JOB_SEARCH_CANDIDATES = Path("C:/My files/Case_studies/job_search/sources/candidates.py")
YC_URL = "https://yc-oss.github.io/api/companies/all.json"


def _session():
    if not hasattr(_local, "s"):
        _local.s = ats.session()
    return _local.s


def variants(name: str, domain: str | None, hints: list[str]) -> list[str]:
    """job_search's variants (hints, alnum-only, hyphenated) + the domain's first label ('getcarbon' from getcarbon.co)."""
    base = name.lower().replace("&", "and")
    v = list(hints) + [re.sub(r"[^a-z0-9]", "", base), re.sub(r"[^a-z0-9]+", "-", base).strip("-")]
    reg = registrable(domain)
    if reg:
        v.append(re.sub(r"[^a-z0-9-]", "", reg.split(".")[0]))
    return list(dict.fromkeys(x for x in v if x))


def sr_variants(name: str, hints: list[str]) -> list[str]:
    """SmartRecruiters company ids are usually CamelCase (job_search)."""
    return list(dict.fromkeys([re.sub(r"[^A-Za-z0-9]", "", name), re.sub(r"[^A-Za-z0-9]", "", name.title())] + hints))


def board_name(a: str, slug: str) -> str | None:
    """The board's own display name, where the ATS exposes one (checked live 2026-12-16)."""
    s = _session()
    try:
        if a == "greenhouse":
            return s.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}", timeout=30).json().get("name")
        if a == "workable":
            return s.get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}", timeout=30).json().get("name")
        if a == "recruitee":
            offers = s.get(f"https://{slug}.recruitee.com/api/offers/", timeout=30).json().get("offers") or []
            return offers[0].get("company_name") if offers else None
        if a == "smartrecruiters":
            c = s.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1", timeout=30).json()
            return ((c.get("content") or [{}])[0].get("company") or {}).get("name")
        if a == "teamtailor":
            r = s.get(f"https://{slug}.teamtailor.com/jobs.rss", timeout=30)
            return ET.fromstring(r.content).findtext("channel/title")
    except Exception:                                   # a missing name is not fatal: identity falls back to evidence
        return None
    return None


BOARD_PAGES = {   # public board pages; they link the company's own website (checked 2026-12-16: legora, exa, kalshi
    # on Ashby, palantir on Lever, prewave on Personio all contain the company domain)
    "ashby": ["https://jobs.ashbyhq.com/{s}"], "lever": ["https://jobs.lever.co/{s}"],
    "lever_eu": ["https://jobs.eu.lever.co/{s}"], "greenhouse": ["https://job-boards.greenhouse.io/{s}"],
    "personio": ["https://{s}.jobs.personio.de/", "https://{s}.jobs.personio.com/"],
    "recruitee": ["https://{s}.recruitee.com/"], "teamtailor": ["https://{s}.teamtailor.com/"],
    "smartrecruiters": ["https://careers.smartrecruiters.com/{s}"], "workable": ["https://apply.workable.com/{s}/"],
}
PAGE_MAX = 300_000


def board_page(a: str, slug: str) -> str:
    """The board's public HTML page (first PAGE_MAX chars), '' if unavailable. Evidence for the domain check."""
    for tpl in BOARD_PAGES.get(a, []):
        try:
            with _sem[a]:
                _pace(a)
                r = _session().get(tpl.format(s=slug), timeout=30)
            if r.status_code == 200:
                return r.text[:PAGE_MAX]
        except Exception:
            continue
    return ""


def probe(c: dict, order: list[str], shuffle: bool = False) -> dict:
    """shuffle: a per-candidate order (seeded by its key, so reruns are reproducible). Without it every worker queued
    on the first ATS's 3 slots (YC run, 2026-12-16: ~20 candidates/min while Ashby answered in 7 s)."""
    found = empty = None
    errors = []
    if c.get("fixed"):                                   # Common Crawl: ATS + slug known from a crawled board URL
        order = [c["fixed"][0]]
    if shuffle and not c.get("fixed"):
        order = order[:]
        random.Random(c["key"]).shuffle(order)
    for a in order:
        if c.get("fixed"):
            slugs = [c["fixed"][1]]
        else:
            slugs = sr_variants(c["name"], c.get("hints", [])) if a == "smartrecruiters" else \
                variants(c["name"], c.get("domain"), c.get("hints", []))
        for slug in slugs:
            try:
                with _sem[a]:
                    _pace(a)
                    res = ats.fetch(a, slug, _session())
            except ats.FetchError as e:
                errors.append(str(e)[:150])
                continue
            if res.status == "found":
                found = (a, slug, res.jobs)
                break
            if res.status == "empty" and not empty:
                empty = (a, slug, [])
        if found:
            break
    hit = found or empty
    row = {"key": c["key"], "source": c["source"], "name": c["name"], "domain": registrable(c.get("domain")),
           "meta": c.get("meta", {}), "error": None}
    if not hit:
        row.update(status="error" if errors else "not_found", error="; ".join(errors[:3]) or None)
        return row
    a, slug, jobs = hit
    labels = [classify(j.title) for j in jobs]
    evidence = [x for j in jobs[:30] for x in (j.url, j.apply_url, (j.description_html or "")[:4000]) if x]
    if c.get("domain"):
        evidence.append(board_page(a, slug))
    bname = board_name(a, slug)
    if c.get("fixed"):
        # No candidate to confuse it with: the slug was read from this very board's crawled URLs.
        decision, reason = "accepted", "slug read from the board's own crawled URLs (Common Crawl)"
        row["name"] = (bname or slug).strip()
    else:
        decision, reason = verify(c["name"], c.get("domain"), bname, evidence)
    row.update(status="found" if found else "empty", ats=a, slug=slug, board_name=bname, jobs_total=len(jobs),
               data_ai_yes=sum(r.is_data_ai == YES for r in labels),
               data_ai_ambiguous=sum(r.is_data_ai == AMBIGUOUS for r in labels),
               identity=decision, identity_reason=reason)
    return row


COLS = ["key", "source", "name", "domain", "status", "ats", "slug", "board_name", "jobs_total", "data_ai_yes",
        "data_ai_ambiguous", "identity", "identity_reason", "meta", "error"]


def save(row: dict) -> None:
    vals = [Jsonb(row.get(k)) if k == "meta" else row.get(k) for k in COLS]
    with db.connect() as conn:
        conn.execute(f"""INSERT INTO discovery_state ({', '.join(COLS)}) VALUES ({', '.join(['%s'] * len(COLS))})
                         ON CONFLICT (key) DO UPDATE SET {', '.join(f'{k} = EXCLUDED.{k}' for k in COLS[1:])},
                         probed_at = now()""", vals)


def run(candidates: list[dict], order: list[str], workers: int = WORKERS, shuffle: bool = False,
        max_minutes: float | None = None) -> dict:
    """max_minutes: time box for one chunk. After it, no NEW candidate starts; finished ones are already saved,
    so the next run resumes exactly there (laptop on battery: work in chunks, 2026-12-16)."""
    deadline = time.monotonic() + max_minutes * 60 if max_minutes else None

    def task(c):
        if deadline and time.monotonic() > deadline:
            return None                                 # time is up: skip without saving (picked up next chunk)
        return probe(c, order, shuffle)

    with db.connect() as conn:
        done = {r["key"] for r in conn.execute("SELECT key FROM discovery_state WHERE status <> 'error'").fetchall()}
    todo = [c for c in candidates if c["key"] not in done]
    print(f"candidates {len(candidates)}; already probed {len(candidates) - len(todo)}; to probe {len(todo)}", flush=True)
    counts: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(task, c) for c in todo]
        for i, f in enumerate(as_completed(futs), 1):
            row = f.result()
            if row is None:
                counts["deferred_to_next_chunk"] = counts.get("deferred_to_next_chunk", 0) + 1
                continue
            save(row)
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            if i % 100 == 0:
                print(f"  {i}/{len(todo)} {counts}", flush=True)
    print(f"done: {counts}", flush=True)
    return counts


# --- candidate sources ---------------------------------------------------------------------------------------------

def seed_candidates() -> list[dict]:
    """The 371 registry companies, with job_search's own slug hints (candidates.py) as part of the input."""
    tree = ast.parse(JOB_SEARCH_CANDIDATES.read_text(encoding="utf-8"))      # read as data, never executed
    cands = next(ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CANDIDATES")
    hints = {}
    for items in cands.values():
        for nm, extra in items:
            hints.setdefault(nm.lower(), []).extend(extra)
    reg = json.loads((config.DATA / "companies.json").read_text(encoding="utf-8"))["companies"]
    return [{"key": f"seed:{c['ats']}:{c['slug']}", "source": "seed", "name": c["name"],
             "hints": list(dict.fromkeys(hints.get(c["name"].lower(), []))),
             "meta": {"recorded_ats": c["ats"], "recorded_slug": c["slug"]}} for c in reg]


def yc_candidates() -> list[dict]:
    """yc-oss list (community-maintained). Only status Active / Public: inactive and acquired companies don't hire."""
    import requests
    data = requests.get(YC_URL, timeout=60, headers={"User-Agent": config.user_agent()}).json()
    out = []
    for c in data:
        if c.get("status") not in ("Active", "Public"):
            continue
        out.append({"key": f"yc:{c['slug']}", "source": "yc", "name": c["name"], "domain": c.get("website"),
                    "meta": {"tags": c.get("tags") or [], "team_size": c.get("team_size"), "industry": c.get("industry"),
                             "batch": c.get("batch"), "status": c.get("status"), "isHiring": c.get("isHiring")}})
    return out


def cc_candidates(crawl: str) -> list[dict]:
    """Slugs from the 7.1 scan, minus boards already in the registry or already probed."""
    data = json.loads((config.DATA / f"cc_slugs_{crawl}.json").read_text(encoding="utf-8"))
    with db.connect() as conn:
        have = {(r["ats"], (r["slug"] or "").lower()) for r in conn.execute(
            "SELECT ats, slug FROM companies UNION SELECT ats, slug FROM discovery_state WHERE ats IS NOT NULL").fetchall()}
    out = []
    for a, slugs in data.items():
        for sl in slugs:
            if (a, sl.lower()) in have:
                continue
            out.append({"key": f"cc:{a}:{sl}", "source": "cc", "name": sl, "fixed": (a, sl), "meta": {"crawl": crawl}})
    return out


def keep_awake() -> None:
    """Windows only: ask the OS not to idle-sleep while THIS process runs (released automatically when it exits;
    the user's power settings are not changed). The YC run stalled for 3 h when the PC slept at 16:00 UTC, 2026-12-16."""
    if sys.platform == "win32":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-awake", action="store_true")
    ap.add_argument("--source", choices=["seed", "yc", "lists", "cc"], required=True)
    ap.add_argument("--crawl", default="CC-MAIN-2026-47")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--order", choices=list(ORDERS), default="default")
    ap.add_argument("--workers", type=int, default=WORKERS)
    ap.add_argument("--max-minutes", type=float, help="time box for this chunk; resume later from where it stopped")
    a = ap.parse_args(argv)
    if a.keep_awake:
        keep_awake()
    if a.source == "cc":
        cands = cc_candidates(a.crawl)
    elif a.source == "lists":
        from .lists import candidates as list_candidates
        with db.connect() as conn:
            probed = {r["domain"] for r in conn.execute(
                "SELECT domain FROM discovery_state WHERE domain IS NOT NULL").fetchall()}
        cands, report = list_candidates(probed)
        for repo, r in report.items():
            print(f"list {repo} @ {r['commit'][:12]}: parsed {r['parsed']}, new candidates {r['new_candidates']}")
    else:
        cands = seed_candidates() if a.source == "seed" else yc_candidates()
    if a.limit:
        cands = cands[: a.limit]
    run(cands, ORDERS[a.order], a.workers, shuffle=a.order == "default", max_minutes=a.max_minutes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
