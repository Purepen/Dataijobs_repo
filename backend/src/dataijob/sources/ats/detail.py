"""Per-job detail endpoints for ATS whose list endpoints carry no description (2.3)."""
from __future__ import annotations

import html

from ..http import _get, _json, session
from ..types import RawJob, _NotFound


# --- per-job detail (2.3) --------------------------------------------------------------------------------------------
# Workable and SmartRecruiters list endpoints carry no description. The pipeline calls fetch_detail only for NEW jobs
# already classified as data/AI, and at most DETAIL_CAP_PER_RUN times per run, so a 500-job board is not 500 requests.
# Workable's endpoint is the one its own careers pages call (v1 and v2 returned identical keys on 2026-12-15); it is
# not in Workable's public docs, so a change there degrades these jobs to "no description", never to an error page.
DETAIL_CAP_PER_RUN = 600           # ~1.2 s each, sequential: ~12 min, inside the 30-min refresh (2026-12-18)

def _sections_html(sections: dict) -> str:
    out = []
    for sec in sections.values():
        if (sec or {}).get("text"):
            title = sec.get("title")
            out.append((f"<h3>{html.escape(title)}</h3>" if title else "") + sec["text"])
    return "\n".join(out)

def fetch_detail(ats_name: str, slug: str, job: RawJob, s=None) -> RawJob:
    """Returns the job with description (and, for SmartRecruiters, the canonical page and apply URLs) filled in.
    not_found -> job unchanged (it may have closed between list and detail). Other failures raise FetchError."""
    s = s or session()
    try:
        if ats_name == "workable":
            d = _json(_get(s, f"https://apply.workable.com/api/v2/accounts/{slug}/jobs/{job.source_meta['shortcode']}"))
            parts = [d.get("description") or "", d.get("requirements") or "", d.get("benefits") or ""]
            job.description_html = "\n".join(p for p in parts if p.strip()) or None
        elif ats_name == "smartrecruiters":
            d = _json(_get(s, job.source_meta["ref"]))
            job.description_html = _sections_html((d.get("jobAd") or {}).get("sections") or {}) or None
            job.url = d.get("postingUrl") or job.url
            job.apply_url = d.get("applyUrl") or job.apply_url
        else:
            raise ValueError(f"{ats_name} lists already include descriptions")
    except _NotFound:
        pass
    return job

NEEDS_DETAIL = {"workable", "smartrecruiters"}
