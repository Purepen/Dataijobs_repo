"""Shared pieces of the ingestion pipeline: candidate, run statistics, dedupe and date helpers."""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from ..classify import llm as classify_llm
from ..sources import ats


EXPIRE_AFTER_MISSES = 2          # D12

LLM_WORKERS = 8                  # parallel Claude calls; the cap check can overshoot by at most LLM_WORKERS - 1 calls

LOG = print

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def group_key(company: str, title: str) -> str:
    """Ported from job_search dupes.group_key: sha1(norm(company)|norm(title))."""
    return hashlib.sha1(f"{_norm(company)}|{_norm(title)}".encode()).hexdigest()

def merge_locations(*locations: str, limit: int = 300) -> str:
    """Ported from job_search dupes.merge_locations."""
    parts: list[str] = []
    for loc in locations:
        for p in (loc or "").split("|"):
            p = p.strip()
            if p and p.lower() not in {x.lower() for x in parts}:
                parts.append(p)
    out = " | ".join(parts)
    return out if len(out) <= limit else out[: limit - 1] + "…"

def listed_at(posted: datetime | None, first_seen: datetime, first_fetch: bool) -> datetime | None:
    """D7: posted_at capped at first_seen; no posted_at -> first_seen, except on a company's first fetch -> NULL
    (sorts last), so a new company's undated backlog never lands on top."""
    if posted is not None:
        return min(posted, first_seen)
    return None if first_fetch else first_seen

@dataclass
class Candidate:
    company_id: int | None              # None for aggregator jobs
    company_name: str
    ats: str
    slug: str
    first_fetch: bool
    raw: ats.RawJob
    list_url: str
    rule_role: str | None
    seniority: str
    label: classify_llm.Label | None = None
    content_policy: str = "full"        # "snippet" for aggregator jobs (D10)
    source_key: str | None = None       # aggregator key ("himalayas"); None = company ATS feed

@dataclass
class RunStats:
    per_source: dict = field(default_factory=lambda: defaultdict(Counter))
    totals: Counter = field(default_factory=Counter)
    failures: dict = field(default_factory=dict)        # source -> reason (failed fetches this run)

    def add(self, source: str, key: str, n: int = 1):
        self.per_source[source][key] += n
        self.totals[key] += n

    def as_json(self):
        return {"totals": dict(self.totals), "sources": {k: dict(v) for k, v in self.per_source.items()},
                "failures": self.failures}
