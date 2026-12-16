"""Golden set v2 for PLAN 4.3b: held-out, live titles WITH descriptions, for the user to review.

Source: a live fetch of the active seed companies in job_search/sources/job_sources.json (read-only), limited to ATS
whose list endpoints carry descriptions (greenhouse, ashby, lever, lever_eu, recruitee, personio).
Sample (seed fixed): 120 rules-AMBIGUOUS + 30 rules-YES + 30 rules-NO-with-data/AI-words; every row has a cleaned
description of >= 300 chars; at most 3 rows per company; no title overlapping the dev set (normalised).
Columns: the v1 columns + company, url, description_excerpt (exactly what the classifier sees: <= 1,000 chars).
is_data_ai / role are EMPTY on every row (v2 has no pre-filled labels at all); seniority pre-filled from rules.
Refuses to overwrite an existing file.
"""
import csv
import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.classify import llm as L  # noqa: E402
from dataijob.core import config  # noqa: E402
from dataijob.classify.rules import AMBIGUOUS, DATA_AI_SIGNAL, NO, YES, classify  # noqa: E402
from dataijob.normalise import snippet  # noqa: E402
from dataijob.sources import ats  # noqa: E402

SEED = Path("C:/My files/Case_studies/job_search/sources/job_sources.json")
DEV = config.DATA / "golden_titles_reviewed.csv"
OUT = config.DATA / "golden_v2.csv"
RNG_SEED = 20261216
WITH_DESC = {"greenhouse", "ashby", "lever", "lever_eu", "recruitee", "personio"}
PER_COMPANY = 3
COLUMNS = ["id", "title", "company", "url", "description_excerpt", "is_data_ai", "role", "seniority", "reviewed_by",
           "notes", "rules_is_data_ai", "rules_role", "rules_seniority"]


def main() -> int:
    if any(a in ("-h", "--help") for a in sys.argv[1:]):   # never run by accident when asked for help (7R, 2026-12-16)
        print(__doc__)
        return 0
    if OUT.exists():
        print(f"{OUT} exists; refusing to overwrite")
        return 1
    dev = {L.norm_title(r["title"]) for r in csv.DictReader(open(DEV, encoding="utf-8-sig"))}
    companies = [c for c in json.loads(SEED.read_text(encoding="utf-8"))["companies"]
                 if c["status"] == "active" and c["ats"] in WITH_DESC]
    pool, failed, seen = [], [], set()
    s = ats.session()

    def one(c):
        return c, ats.fetch(c["ats"], c["slug"], s)

    with ThreadPoolExecutor(max_workers=config.INGEST_WORKERS) as ex:
        for f in as_completed([ex.submit(one, c) for c in companies]):
            try:
                c, res = f.result()
            except ats.FetchError as e:
                failed.append(str(e)[:120])
                continue
            for j in res.jobs:
                n = L.norm_title(j.title)
                ex_text = L.excerpt(j.description_html)
                full = snippet(j.description_html, 100000) if j.description_html else None
                if not n or n in dev or n in seen or not full or len(full) < 300:
                    continue
                seen.add(n)
                pool.append({"title": j.title.strip(), "company": c["company"], "url": j.url,
                             "description_excerpt": ex_text, "r": classify(j.title)})
    print(f"companies fetched: {len(companies) - len(failed)}/{len(companies)}; failed: {len(failed)}; "
          f"candidate titles: {len(pool)}")

    rng = random.Random(RNG_SEED)
    rng.shuffle(pool)
    per_company = defaultdict(int)

    def take(pred, n):
        out = []
        for p in pool:
            if len(out) == n:
                break
            if pred(p) and per_company[p["company"]] < PER_COMPANY and not p.get("taken"):
                p["taken"] = True
                per_company[p["company"]] += 1
                out.append(p)
        return out

    amb = take(lambda p: p["r"].is_data_ai == AMBIGUOUS, 120)
    yes = take(lambda p: p["r"].is_data_ai == YES, 30)
    nos = take(lambda p: p["r"].is_data_ai == NO and DATA_AI_SIGNAL.search(p["title"]), 30)
    rows = amb + yes + nos
    rng.shuffle(rows)
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for i, p in enumerate(rows, 1):
            r = p["r"]
            w.writerow({"id": i, "title": p["title"], "company": p["company"], "url": p["url"],
                        "description_excerpt": p["description_excerpt"], "is_data_ai": "", "role": "",
                        "seniority": r.seniority, "reviewed_by": "", "notes": "",
                        "rules_is_data_ai": r.is_data_ai, "rules_role": r.role or "", "rules_seniority": r.seniority})
    print(f"wrote {len(rows)} rows: ambiguous {len(amb)}, rules-yes {len(yes)}, rules-no {len(nos)}; "
          f"companies: {len({p['company'] for p in rows})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
