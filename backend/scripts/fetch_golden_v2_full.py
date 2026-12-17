"""4.3c retest input: the FULL description of each golden-v2 row, fetched live from the same company boards.

Why: golden_v2.csv stores only the first ~1,000 characters (what the old excerpt fed the classifier), which are often
company boilerplate (limitation recorded in PROGRESS 4.3b before any test). To test a role-focused excerpt the full
text is needed. Labels and titles are not touched. Rows whose posting is gone keep the CSV excerpt (counted).
Matching: same company board (companies table: name -> ats, slug), then exact posting URL, else exact title.
Output: data/golden_v2_full.json {row id: description_html}.
Run: uv run python scripts/fetch_golden_v2_full.py
"""
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config, db  # noqa: E402
from dataijob.sources import ats  # noqa: E402

GOLDEN = config.DATA / "golden_v2.csv"
OUT = config.DATA / "golden_v2_full.json"


def main() -> int:
    rows = list(csv.DictReader(open(GOLDEN, encoding="utf-8-sig", newline="")))
    with db.connect() as conn:
        boards = {}
        for r in conn.execute("SELECT name, ats, slug FROM companies").fetchall():
            boards.setdefault(r["name"].strip().lower(), []).append((r["ats"], r["slug"]))
    names = {r["company"].strip().lower() for r in rows}
    s = ats.session()

    def one(name):
        jobs = []
        for a, slug in boards.get(name, []):
            try:
                jobs += ats.fetch(a, slug, s).jobs
            except ats.FetchError as e:
                print(f"  fetch failed {name} {a}/{slug}: {str(e)[:100]}")
        return name, jobs

    with ThreadPoolExecutor(max_workers=6) as ex:
        fetched = dict(ex.map(one, sorted(names)))
    out, by_url, by_title, missing = {}, 0, 0, []
    for r in rows:
        jobs = fetched.get(r["company"].strip().lower(), [])
        hit = next((j for j in jobs if j.url == r["url"] and j.description_html), None)
        if hit:
            by_url += 1
        else:
            hit = next((j for j in jobs if j.title.strip() == r["title"].strip() and j.description_html), None)
            by_title += bool(hit)
        if hit:
            out[r["id"]] = hit.description_html
        else:
            missing.append(r["id"])
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"rows {len(rows)}; full text by url {by_url}, by title {by_title}; gone (keep CSV excerpt) {len(missing)}; "
          f"companies without a board in the table: {sorted(n for n in names if n not in boards)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
