"""PLAN 4.3: rules + LLM over the user-reviewed golden set, against D15.

Definitions fixed BEFORE the first run (2026-12-16), so the bar cannot move afterwards:
  precision      = TP / (TP + FP) on is_data_ai                     (D15: >= 95 %)
  role accuracy  = same role / TP  (titles both sides call data/AI)  (D15: >= 90 %)
  recall         = TP / (TP + FN)  -- reported, no threshold
Titles the LLM could not label count as predicted "no" (a missed job, never a free pass).
Run: uv run python scripts/eval_golden.py --cap N [--golden FILE] [--label NAME] [--version V] [--descriptions SRC]
  --descriptions none       titles only (the original 4.3 run)
                 jobsearch  dev set: description looked up read-only in job_search/data/jobs.db by exact title
                 csv        golden set v2: the file's own `description_excerpt` column
                 full       golden set v2: full live text from data/golden_v2_full.json (CSV excerpt if gone)
The original 300 (golden_titles_reviewed.csv) is the DEVELOPMENT set since 2026-12-16 (PLAN 4.3a): its scores
guide prompt changes and are never acceptance results. Acceptance = one run on golden set v2 (4.3c).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.classify import llm as L  # noqa: E402
from dataijob.core import config  # noqa: E402

import sqlite3

JOB_SEARCH_DB = Path("C:/My files/Case_studies/job_search/data/jobs.db")


def _descriptions(rows, source):
    if source == "none":
        return [None] * len(rows)
    if source == "csv":
        return [r.get("description_excerpt") or None for r in rows]
    if source == "full":
        full = json.loads((config.DATA / "golden_v2_full.json").read_text(encoding="utf-8"))
        return [full.get(r["id"]) or r.get("description_excerpt") or None for r in rows]
    c = sqlite3.connect(f"file:{JOB_SEARCH_DB}?mode=ro", uri=True)
    out = []
    for r in rows:
        d = c.execute("SELECT description FROM jobs WHERE title = ? AND LENGTH(description) >= 300 "
                      "ORDER BY LENGTH(description) DESC LIMIT 1", (r["title"],)).fetchone()
        out.append(d[0] if d else None)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=int, required=True)
    ap.add_argument("--golden", default=str(config.DATA / "golden_titles_reviewed.csv"))
    ap.add_argument("--label", default="4_3")
    ap.add_argument("--version", type=int, default=L.PROMPT_VERSION)
    ap.add_argument("--descriptions", choices=["none", "jobsearch", "csv", "full"], default="none")
    ap.add_argument("--provider", choices=["anthropic", "openrouter"], default="anthropic",
                    help="openrouter: no cache, no ledger, no database (free-model comparison)")
    ap.add_argument("--model", default=None, help="OpenRouter model id, e.g. openai/gpt-oss-120b:free")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.golden, encoding="utf-8-sig", newline="")))
    descs = _descriptions(rows, a.descriptions)
    pairs = list(zip([r["title"] for r in rows], descs))
    if a.provider == "openrouter":
        by_pos = L.classify_nostore(pairs, client=L.OpenRouterClient(), model=a.model, version=a.version)
    else:
        by_pos = L.classify_jobs(pairs, cap=a.cap, version=a.version)
    labels = {rows[i]["title"]: lab for i, lab in by_pos.items()}
    tp = fp = fn = tn = role_ok = 0
    errors = []
    for r in rows:
        lab = labels.get(r["title"])
        pred_yes, pred_role = (lab.is_data_ai, lab.role) if lab else (False, None)
        gold_yes = r["is_data_ai"] == "yes"
        src = lab.source if lab else "unlabelled"
        if pred_yes and gold_yes:
            tp += 1
            role_ok += pred_role == r["role"]
            if pred_role != r["role"]:
                errors.append({"kind": "wrong_role", "title": r["title"], "gold": r["role"], "pred": pred_role, "by": src})
        elif pred_yes:
            fp += 1
            errors.append({"kind": "false_positive", "title": r["title"], "pred": pred_role, "by": src})
        elif gold_yes:
            fn += 1
            errors.append({"kind": "false_negative", "title": r["title"], "gold": r["role"], "by": src})
        else:
            tn += 1
    m = {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
         "precision": tp / (tp + fp) if tp + fp else 0.0,
         "role_accuracy": role_ok / tp if tp else 0.0,
         "recall": tp / (tp + fn) if tp + fn else 0.0,
         "unlabelled": sum(1 for r in rows if r["title"] not in labels),
         "by_source": {s: sum(1 for v in labels.values() if v.source == s) for s in ("rules", "cache", "llm")}}
    m["passes_d15"] = m["precision"] >= 0.95 and m["role_accuracy"] >= 0.90
    m.update({"provider": a.provider, "model": a.model or L.MODEL,
              "golden": Path(a.golden).name, "prompt_version": a.version, "descriptions": a.descriptions,
              "with_description": sum(1 for d in descs if d)})
    OUT = config.DATA / f"eval_{a.label}.json"
    OUT.write_text(json.dumps({"metrics": m, "errors": errors}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(m, indent=1))
    for e in errors:
        print(f"  {e['kind']:15} [{e['by']:5}] {e['title'][:70]!r} gold={e.get('gold', '-')} pred={e.get('pred', '-')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
