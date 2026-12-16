"""Capture real ATS responses as test fixtures (PLAN 2.2). Fixtures are captured, never hand-written (GUARDRAILS 4.8).

Run:  uv run python scripts/capture_ats_fixtures.py [name ...] [--force]
Existing fixtures are NOT overwritten unless --force: tests assert values read from them, and live data moves.
Writes backend/tests/fixtures/ats/<name>.(json|xml), trimmed to at most 5 jobs, top-level structure untouched.
Slugs are real companies from job_search/sources/job_sources.json (status active, 2026-10-03 registry).
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataijob.core import config  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "ats"
KEEP = 5
NOT_A_COMPANY = "dataijob-no-such-company-x7"

# name -> (url, list key or None for a bare list / "xml")
CAPTURES = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/databricks/jobs?content=true", "jobs"),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/openai?includeCompensation=true", "jobs"),
    "lever": ("https://api.lever.co/v0/postings/palantir?mode=json", None),
    "workable": ("https://apply.workable.com/api/v1/widget/accounts/huggingface", "jobs"),
    "recruitee": ("https://bunq.recruitee.com/api/offers/", "offers"),
    # ottonova/adverity no longer resolve on either TLD (2026-12-15); prewave answers on .de, ada on .com
    "personio": ("https://prewave.jobs.personio.de/xml", "xml"),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/Nexthink/postings?limit=100&offset=0", "content"),
    # Teamtailor (2.4): public RSS per career site; verified on tibber, backtick, career (2026-12-15)
    "teamtailor": ("https://career.teamtailor.com/jobs.rss", "rss"),
    "teamtailor_tibber": ("https://tibber.teamtailor.com/jobs.rss", "rss"),     # custom domain jobs.tibber.com
    # salary fixtures (2.5): boards where live data had filled salary fields on 2026-12-15
    "recruitee_salary": ("https://ubimet.recruitee.com/api/offers/", "offers"),
    "lever_salary": ("https://api.lever.co/v0/postings/provectus?mode=json", None),
    # per-job detail endpoints (2.3): the list endpoints of these two carry no description
    "workable_detail": ("https://apply.workable.com/api/v2/accounts/huggingface/jobs/81B46579FE", "_none"),
    "smartrecruiters_detail": ("https://api.smartrecruiters.com/v1/companies/Nexthink/postings/744000167132772", "_none"),
    # unknown companies: how each ATS says "no such board" (needed for 5.4 / D12)
    "greenhouse_unknown": (f"https://boards-api.greenhouse.io/v1/boards/{NOT_A_COMPANY}/jobs?content=true", "jobs"),
    "smartrecruiters_unknown": (f"https://api.smartrecruiters.com/v1/companies/{NOT_A_COMPANY}/postings?limit=100", "content"),
    "ashby_unknown": (f"https://api.ashbyhq.com/posting-api/job-board/{NOT_A_COMPANY}", "jobs"),
    "teamtailor_unknown": (f"https://{NOT_A_COMPANY}.teamtailor.com/jobs.rss", "_none"),
}


def main() -> int:
    if any(a in ("-h", "--help") for a in sys.argv[1:]):   # never run by accident when asked for help (7R, 2026-12-16)
        print(__doc__)
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = config.user_agent()
    args = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv
    summary = json.loads((OUT / "_captured.json").read_text(encoding="utf-8")) if (OUT / "_captured.json").exists() else {}
    for name, (url, key) in CAPTURES.items():
        if args and name not in args:
            continue
        if not force and any((OUT / f"{name}.{ext}").exists() for ext in ("json", "xml")):
            print(f"{name:24} exists, skipped (use --force)")
            continue
        r = s.get(url, timeout=40, allow_redirects=False)
        meta = {"url": url, "status": r.status_code, "content_type": r.headers.get("content-type", "")}
        if key == "rss":
            root = ET.fromstring(r.content)
            ch = root.find("channel")
            items = ch.findall("item")
            for it in items[KEEP:]:
                ch.remove(it)
            (OUT / f"{name}.xml").write_bytes(r.content if not items[KEEP:] else ET.tostring(root, encoding="utf-8", xml_declaration=True))
            meta["jobs_total"] = len(items)
        elif key == "xml":
            root = ET.fromstring(r.content)
            positions = root.findall("position")
            for p in positions[KEEP:]:
                root.remove(p)
            (OUT / f"{name}.xml").write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))
            meta["jobs_total"] = len(positions)
        else:
            try:
                body = r.json()
            except ValueError:
                body = {"_non_json_body": r.text[:2000]}
            def _has_pay(j):
                return bool(isinstance(j, dict) and (j.get("salaryRange") or any(v is not None for v in (j.get("salary") or {}).values())))
            if name.endswith("_salary"):
                if isinstance(body, list):
                    body.sort(key=lambda j: not _has_pay(j))
                elif isinstance(body, dict) and isinstance(body.get(key), list):
                    body[key].sort(key=lambda j: not _has_pay(j))
            if key is None and isinstance(body, list):
                meta["jobs_total"] = len(body)
                body = body[:KEEP]
            elif isinstance(body, dict) and isinstance(body.get(key), list):
                meta["jobs_total"] = len(body[key])
                body[key] = body[key][:KEEP]
            (OUT / f"{name}.json").write_text(json.dumps({"_capture": meta, "body": body}, indent=1, ensure_ascii=False),
                                              encoding="utf-8")
        summary[name] = meta
        print(f"{name:24} HTTP {meta['status']}  jobs_total={meta.get('jobs_total')}")
    (OUT / "_captured.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
