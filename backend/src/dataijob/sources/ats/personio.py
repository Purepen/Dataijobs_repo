"""personio public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import requests

from ..http import TIMEOUT_S, get_resolving
from ..types import FetchError, FetchResult, RawJob
from ._common import _join, _result


def personio(slug: str, s) -> FetchResult:
    """Personio hosts boards on .com or .de; a slug with neither host is not_found (2026-12-15: ottonova, adverity)."""
    for tld in ("com", "de"):
        url = f"https://{slug}.jobs.personio.{tld}/xml"
        try:
            r = get_resolving(s, url, timeout=TIMEOUT_S, allow_redirects=False)
        except requests.ConnectionError:
            continue        # host does not resolve on this TLD, even after the temporary-DNS retries
        except requests.RequestException as e:
            raise FetchError(f"{url}: {type(e).__name__}: {e}")
        if r.status_code != 200 or not r.text.lstrip().startswith("<?xml"):
            continue
        try:
            root = ET.fromstring(r.content)
        except ET.ParseError as e:
            raise FetchError(f"{url}: bad XML ({e})")
        jobs = []
        for p in root.findall("position"):
            offices = [p.findtext("office", "")] + [o.text or "" for o in p.findall("additionalOffices/office")]
            pid = p.findtext("id", "")
            page = p.findtext("applyUrl") or f"https://{slug}.jobs.personio.{tld}/job/{pid}"
            jobs.append(RawJob(
                title=p.findtext("name", ""), url=page, apply_url=page,
                location_raw=_join(*offices),
                description_html=p.findtext("jobDescriptionCombined") or None,
                posted_raw=p.findtext("createdAt"),
                source_meta={"id": pid, "seniority": p.findtext("seniority"), "schedule": p.findtext("schedule")},
            ))
        return _result(jobs)
    return FetchResult("not_found", [])
