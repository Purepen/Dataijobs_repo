"""Curated GitHub company lists -> probe candidates (PLAN 7.3). Each list is pinned to the commit read on 2026-12-17.

Formats were inspected before writing the parser:
  gmberton/awesome-machine-learning-startups   table rows  |[Name](website)|[Link](linkedin)|year|...   (2,219 rows)
  alexchalakov/awesome-generative-ai-companies bullets     - [Name](website) - description
  yanirs/established-remote                    table rows  [Name](website) | field | stack | ...      (78 rows)
`ai_list`: the first two are AI-company lists, so promotion treats their companies like YC's AI tags (6.4);
established-remote is not AI-specific, so its companies need real data/AI jobs to become active.
"""
from __future__ import annotations

import re

import requests

from ..core import config
from .verify import registrable

LISTS = [
    {"repo": "gmberton/awesome-machine-learning-startups", "commit": "b5e8a97ce33837dbbd70b7b1b7e8fd0fab72437c",
     "path": "README.md", "ai_list": True},
    {"repo": "alexchalakov/awesome-generative-ai-companies", "commit": "22730e9cfa2082161c10b30b0fcc3ff819be78e9",
     "path": "readme.md", "ai_list": True},
    {"repo": "yanirs/established-remote", "commit": "8048f6aa809123ff7021d6373ab333fa56798363",
     "path": "README.md", "ai_list": False},
]
ROW = re.compile(r"^(?:\|\s*|-\s+)?\[([^\]]+)\]\((https?://[^)\s]+)\)")
NOT_COMPANY = {"github.com", "linkedin.com", "crunchbase.com", "dealroom.co", "awesome.re", "github.io",
               "remoterocketship.com", "yanirseroussi.com", "twitter.com", "x.com"}


def parse(text: str) -> list[tuple[str, str]]:
    out, seen = [], set()
    for line in text.splitlines():
        m = ROW.match(line.strip())
        if not m:
            continue
        name, url = m.group(1).strip(), m.group(2)
        dom = registrable(url)
        if not dom or dom in NOT_COMPANY or dom in seen or name.lower() in ("link", "job", "jobs"):
            continue
        seen.add(dom)
        out.append((name, url))
    return out


def candidates(already_probed_domains: set[str]) -> tuple[list[dict], dict]:
    s = requests.Session()
    s.headers["User-Agent"] = config.user_agent()
    out, report, taken = [], {}, set(already_probed_domains)
    for lst in LISTS:
        url = f"https://raw.githubusercontent.com/{lst['repo']}/{lst['commit']}/{lst['path']}"
        rows = parse(s.get(url, timeout=60).text)
        new = 0
        for name, site in rows:
            dom = registrable(site)
            if dom in taken:
                continue
            taken.add(dom)
            new += 1
            short = lst["repo"].split("/")[1]
            out.append({"key": f"list:{short}:{dom}", "source": f"list:{short}", "name": name, "domain": site,
                        "meta": {"list": lst["repo"], "commit": lst["commit"], "ai_list": lst["ai_list"]}})
        report[lst["repo"]] = {"commit": lst["commit"], "parsed": len(rows), "new_candidates": new}
    return out, report
