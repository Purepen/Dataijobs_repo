"""Remote OK API (terms reviewed 2026-12-17: allowed with a FOLLOWED link (no nofollow) to the Remote OK job URL and
"Remote OK" named as the source; no Remote OK logo). Element 0 of the JSON array is the legal notice, not a job."""
from __future__ import annotations

from ..http import _get, _json
from ..types import FetchError, FetchResult, RawJob

URL = "https://remoteok.com/api"


def remoteok(s) -> FetchResult:
    data = _json(_get(s, URL))
    if not isinstance(data, list) or not data or "legal" not in data[0]:
        raise FetchError(f"remoteok: unexpected response shape ({type(data).__name__})")
    jobs = []
    for j in data[1:]:
        url = j.get("url") or ""
        jobs.append(RawJob(
            title=(j.get("position") or "").strip(), url=url, apply_url=url,     # link back to the Remote OK page (terms)
            location_raw=("Remote: " + j["location"]) if j.get("location") else "Remote",
            description_html=j.get("description") or None,
            posted_raw=j.get("epoch") or j.get("date"),
            remote_hint="remote",
            company=(j.get("company") or "").strip() or None,
            source_meta={"id": j.get("id"), "tags": j.get("tags") or []},
        ))
    return FetchResult("found" if jobs else "empty", jobs)
