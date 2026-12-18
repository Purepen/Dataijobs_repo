"""Probe candidate companies for a live ATS board (PLAN 6.1–6.2), generalising job_search's probe_sources.probe.

Per candidate: slug variants from the name, the website domain and any hints, tried on each ATS in order; the first
board WITH jobs wins, else the first empty board. Each finished candidate is written to `discovery_state` at once, so
an interrupted run resumes (rows with status 'error' are retried). Politeness: at most HOST_CONCURRENCY requests in
flight per ATS host; thread-local HTTP sessions.

Run: uv run python -m dataijob.discovery.probe --source seed|yc [--limit N] [--order default|jobsearch]
"""
from __future__ import annotations

import argparse
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from xml.etree import ElementTree as ET

from psycopg.types.json import Jsonb

from ..classify.rules import AMBIGUOUS, YES, classify
from ..core import db
from ..sources import ats
from .candidates import cc_candidates, seed_candidates, yc_candidates
from .pacing import HOST_CONCURRENCY, MIN_GAP_S, ORDERS, _pace, _sem, _session, keep_awake  # noqa: F401
from .verify import registrable, verify


WORKERS = 48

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

# Subdomain ATS that drop connections under load: at most 2 slug guesses each (lists chunk 1, 2026-12-17: watchdog
# stopped at 14 errors / 40, mostly teamtailor + recruitee ConnectionError). They still gave ~11 % of list finds.
LIGHT_ATS = {"teamtailor", "recruitee"}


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
            if a in LIGHT_ATS and len(slugs) > 2:
                slugs = [slugs[0], slugs[-1]]           # first guess (hint or plain name) + the website-domain label
        for slug in slugs:
            try:
                with _sem[a]:
                    _pace(a)
                    res = ats.fetch(a, slug, _session())
            except ats.FetchError as e:
                msg = str(e)                                # keep the END too: the root cause ("Caused by …") is there
                errors.append(msg if len(msg) <= 300 else msg[:100] + " … " + msg[-200:])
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

STALL_MINUTES = 3          # watchdog: stop the chunk if nothing was saved for this long
ERROR_WINDOW, MAX_ERROR_RATE = 40, 0.30   # ... or if errors exceed this share of the last ERROR_WINDOW results


def run(candidates: list[dict], order: list[str], workers: int = WORKERS, shuffle: bool = False,
        max_minutes: float | None = None, stall_minutes: float = STALL_MINUTES) -> dict:
    """max_minutes: time box for one chunk. After it, no NEW candidate starts; finished ones are already saved,
    so the next run resumes exactly there (laptop on battery: work in chunks, 2026-12-16).
    Watchdog (user, 2026-12-17: "always check … so that we don't spend time waiting for a failed experiment which was
    silent"): the chunk also stops early when nothing is saved for `stall_minutes`, or when errors exceed
    MAX_ERROR_RATE of the last ERROR_WINDOW results, and prints WATCHDOG with the reason."""
    deadline = time.monotonic() + max_minutes * 60 if max_minutes else None
    state = {"last_save": time.monotonic(), "recent": [], "stop": None}

    def task(c):
        if state["stop"] or (deadline and time.monotonic() > deadline):
            return None                                 # time is up / watchdog fired: skip, picked up next chunk
        return probe(c, order, shuffle)

    def watchdog():
        while not state.get("done"):
            time.sleep(5)
            idle = (time.monotonic() - state["last_save"]) / 60
            if idle >= stall_minutes and not state["stop"]:
                state["stop"] = f"no result saved for {idle:.1f} min (stalled)"
            recent = state["recent"][-ERROR_WINDOW:]
            if len(recent) >= ERROR_WINDOW and sum(recent) / len(recent) > MAX_ERROR_RATE and not state["stop"]:
                state["stop"] = f"{sum(recent)} errors in the last {len(recent)} results"
            if state["stop"]:
                print(f"WATCHDOG: stopping this chunk: {state['stop']}", flush=True)
                return

    threading.Thread(target=watchdog, daemon=True).start()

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
            state["last_save"] = time.monotonic()
            state["recent"].append(row["status"] == "error")
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            if i % 100 == 0:
                print(f"  {i}/{len(todo)} {counts}", flush=True)
    state["done"] = True
    if state["stop"]:
        counts["watchdog"] = state["stop"]
    print(f"done: {counts}", flush=True)
    return counts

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
            # domains with a real result; an "error" row is retried (it was skipped forever before 2026-12-18)
            probed = {r["domain"] for r in conn.execute(
                "SELECT domain FROM discovery_state WHERE domain IS NOT NULL AND status <> 'error'").fetchall()}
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
