"""Where probe candidates come from: the seed registry, YC, Common Crawl slugs."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from ..core import config, db


JOB_SEARCH_CANDIDATES = Path("C:/My files/Case_studies/job_search/sources/candidates.py")

YC_URL = "https://yc-oss.github.io/api/companies/all.json"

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
