"""PLAN 7.4: active data/AI jobs per D1 region after one fresh full pipeline run.

A job can sit in several regions (migration 002), so region rows can add up to more than the job total.
Regions under THRESHOLD active jobs are flagged for aggregator focus (threshold chosen in PLAN 7.4, not derived).
Refuses to report unless the latest run finished without an error (the report must describe a complete run).
Writes backend/data/region_report.md and prints it.
Run: uv run python scripts/region_report.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config, db, taxonomy  # noqa: E402

THRESHOLD = 50
OUT = config.DATA / "region_report.md"


def main() -> int:
    with db.connect() as c:
        run = c.execute("SELECT id, trigger, started, finished, error FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        if not run or run["finished"] is None or run["error"]:
            print(f"latest run is not a complete run: {run}")
            return 1
        total = c.execute("SELECT count(*) n FROM jobs WHERE status = 'active'").fetchone()["n"]
        per = {r["region"]: r["n"] for r in c.execute(
            "SELECT unnest(regions) region, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
        unknown = c.execute("SELECT count(*) n FROM jobs WHERE status = 'active' AND regions = '{}'").fetchone()["n"]
        by_kind = {r["k"]: r["n"] for r in c.execute(
            "SELECT content_policy k, count(*) n FROM jobs WHERE status = 'active' GROUP BY 1").fetchall()}
    lines = ["# Regional coverage (PLAN 7.4)", "",
             f"Run **{run['id']}** ({run['trigger']}), {run['started']:%Y-%m-%d %H:%M} → {run['finished']:%H:%M} UTC. "
             f"Active jobs: **{total}** ({', '.join(f'{k} {v}' for k, v in sorted(by_kind.items()))}).", "",
             "| Region | Active jobs | Flag (< 50) |", "|---|---|---|"]
    for t in taxonomy.REGIONS:
        n = per.get(t.key, 0)
        lines.append(f"| {t.label} | {n} | {'**low**' if n < THRESHOLD else ''} |")
    lines += [f"| No region detected | {unknown} | |", "",
              "A job listed in several regions is counted in each, so the rows add up to more than the total."]
    text = "\n".join(lines) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
