"""Build the golden set for user review (PLAN 3.5). Run once; the user then edits backend/data/golden_titles.csv.

Sampling (seed fixed, read-only from job_search/data/jobs.db, titles used in unit tests excluded to avoid overfitting):
  80  rules say YES   (8 per role)                      -> pre-filled for the user to confirm or correct
  120 rules say AMBIGUOUS                               -> is_data_ai / role LEFT EMPTY: these are what the LLM will
                                                           decide, so pre-filling them would make Day 4's measure circular
  60  rules say NO but the title has data/AI words      -> pre-filled "no" (precision traps: sales, annotation, ...)
  40  rules say NO, no data/AI words                    -> pre-filled "no"
Seniority is pre-filled from rules on every row (rules alone decide seniority; the user corrects it).
Refuses to overwrite an existing golden file.
"""
import csv
import random
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config  # noqa: E402
from dataijob.classify.rules import AMBIGUOUS, DATA_AI_SIGNAL, NO, YES, classify  # noqa: E402
from dataijob.core.taxonomy import ROLES  # noqa: E402

DB = Path("C:/My files/Case_studies/job_search/data/jobs.db")
OUT = config.DATA / "golden_titles.csv"
SEED = 20261215
COLUMNS = ["id", "title", "is_data_ai", "role", "seniority", "reviewed_by", "notes",
           "rules_is_data_ai", "rules_role", "rules_seniority"]


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def main() -> int:
    if any(a in ("-h", "--help") for a in sys.argv[1:]):   # never run by accident when asked for help (7R, 2026-12-16)
        print(__doc__)
        return 0
    if OUT.exists():
        print(f"{OUT} exists; refusing to overwrite a golden set that may already be reviewed")
        return 1
    tests = (config.BACKEND / "tests" / "test_classify_rules.py").read_text(encoding="utf-8")
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    seen, pool = set(), []
    for (t,) in c.execute("SELECT DISTINCT title FROM jobs WHERE title != ''"):
        n = _norm(t)
        if n and n not in seen and f'"{t}"' not in tests:
            seen.add(n)
            pool.append((t.strip(), classify(t)))
    rng = random.Random(SEED)
    pick = []
    for role in ROLES:
        cands = [x for x in pool if x[1].is_data_ai == YES and x[1].role == role.key]
        pick += rng.sample(cands, min(8, len(cands)))
    amb = [x for x in pool if x[1].is_data_ai == AMBIGUOUS]
    no_sig = [x for x in pool if x[1].is_data_ai == NO and DATA_AI_SIGNAL.search(x[0])]
    no_plain = [x for x in pool if x[1].is_data_ai == NO and not DATA_AI_SIGNAL.search(x[0])]
    pick += rng.sample(amb, 120) + rng.sample(no_sig, 60) + rng.sample(no_plain, 40)
    rng.shuffle(pick)

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:   # BOM so Excel opens UTF-8 correctly
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for i, (title, r) in enumerate(pick, 1):
            prefill = r.is_data_ai != AMBIGUOUS
            w.writerow({"id": i, "title": title,
                        "is_data_ai": r.is_data_ai if prefill else "", "role": (r.role or "") if prefill else "",
                        "seniority": r.seniority, "reviewed_by": "", "notes": "",
                        "rules_is_data_ai": r.is_data_ai, "rules_role": r.role or "", "rules_seniority": r.seniority})
    counts = {k: sum(1 for _, r in pick if r.is_data_ai == k) for k in (YES, AMBIGUOUS, NO)}
    print(f"wrote {len(pick)} rows to {OUT}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
