"""teamtailor public job feed (moved from sources/ats.py in Day 7R; logic unchanged)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from ..http import _get
from ..types import FetchError, FetchResult, RawJob
from ._common import _join, _result, _workplace


TT_NS = "{https://teamtailor.com/locations}"

def teamtailor(slug: str, s) -> FetchResult:
    """Public RSS on every Teamtailor career site (D18 verified 2026-12-15 on tibber, backtick, career).
    It ignores ?page= and returned every job (career: 14 in feed = 14 on the careers page). Custom domains redirect."""
    r = _get(s, f"https://{slug}.teamtailor.com/jobs.rss")
    try:
        root = ET.fromstring(r.content)
    except ET.ParseError as e:
        raise FetchError(f"teamtailor {slug}: bad RSS ({e})")
    jobs = []
    for it in root.iter("item"):
        locs = it.findall(f"{TT_NS}locations/{TT_NS}location")
        names = [_join(l.findtext(f"{TT_NS}city"), l.findtext(f"{TT_NS}country")).replace(" | ", ", ") for l in locs]
        link = it.findtext("link") or ""
        jobs.append(RawJob(
            title=(it.findtext("title") or "").strip(), url=link, apply_url=link,
            location_raw=_join(*names),
            description_html=it.findtext("description") or None,
            posted_raw=it.findtext("pubDate"),                  # RFC 822
            country_hints=[c for c in (l.findtext(f"{TT_NS}country") for l in locs) if c],
            remote_hint=_workplace(it.findtext("remoteStatus")),
            source_meta={"guid": it.findtext("guid"), "department": it.findtext(f"{TT_NS}department"),
                         "remoteStatus": it.findtext("remoteStatus")},
        ))
    return _result(jobs)
