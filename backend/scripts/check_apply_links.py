"""PLAN 14.2 check: follow the stored apply link of N active jobs per ATS and record where it ends.

Pass = the link lands on the ATS's own application page with 0 extra redirects, for >= 90 % of sampled jobs.
Run: uv run python scripts/check_apply_links.py [--per-ats 10]
Writes data/apply_links_check.json and prints a table for PROGRESS. One request per second, GET only.
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config, db  # noqa: E402

# The ATS's own hosts: landing here means the visitor is on the application page, not a company wrapper.
OWN = {"greenhouse": ("greenhouse.io",), "lever": ("lever.co",), "ashby": ("ashbyhq.com",),
       "workable": ("workable.com",), "smartrecruiters": ("smartrecruiters.com",), "recruitee": ("recruitee.com",),
       "personio": ("personio.de", "personio.com"), "teamtailor": ("teamtailor.com",)}


def own(ats: str, host: str) -> bool:
    return any(host == h or host.endswith("." + h) for h in OWN.get(ats, ()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-ats", type=int, default=10)
    a = ap.parse_args()
    with db.connect() as c:
        rows = c.execute("""SELECT * FROM (
                              SELECT id, split_part(source, ':', 1) AS ats, apply_url,
                                     row_number() OVER (PARTITION BY split_part(source, ':', 1) ORDER BY random()) AS n
                              FROM jobs WHERE status = 'active' AND apply_url IS NOT NULL) s
                            WHERE n <= %s ORDER BY ats""", (a.per_ats,)).fetchall()
    http = httpx.Client(timeout=20, follow_redirects=False,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) dataijob-linkcheck"})
    results, by = [], defaultdict(lambda: {"n": 0, "direct": 0, "redirected": 0, "off_ats": 0, "error": 0})
    for r in rows:
        url, hops, status = r["apply_url"], 0, None
        try:
            while True:
                resp = http.get(url)
                status = resp.status_code
                if status in (301, 302, 303, 307, 308) and hops < 6:
                    url = str(httpx.URL(url).join(resp.headers["location"]))
                    hops += 1
                    continue
                break
        except Exception as e:
            status = type(e).__name__
        host = httpx.URL(url).host
        b = by[r["ats"]]
        b["n"] += 1
        if not isinstance(status, int) or status >= 400:
            kind = "error"
        elif not own(r["ats"], host):
            kind = "off_ats"
        elif hops:
            kind = "redirected"
        else:
            kind = "direct"
        b[kind] += 1
        results.append({"id": r["id"], "ats": r["ats"], "apply_url": r["apply_url"], "final": url, "hops": hops,
                        "status": status, "kind": kind})
        time.sleep(1)
    out = config.DATA / "apply_links_check.json"
    out.write_text(json.dumps({"by_ats": by, "results": results}, indent=1), encoding="utf-8")
    print("| ATS | sampled | direct | redirected (same ATS) | lands off the ATS | error |")
    print("|---|---|---|---|---|---|")
    tot = defaultdict(int)
    for ats, b in sorted(by.items()):
        print(f"| {ats} | {b['n']} | {b['direct']} | {b['redirected']} | {b['off_ats']} | {b['error']} |")
        for k, v in b.items():
            tot[k] += v
    share = tot["direct"] / tot["n"] if tot["n"] else 0
    print(f"\ndirect: {tot['direct']}/{tot['n']} = {share:.0%} (bar >= 90 %) -> {'PASS' if share >= 0.9 else 'FAIL'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
