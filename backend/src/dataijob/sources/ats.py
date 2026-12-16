"""Company ATS job feeds (ported from job_search/sources/probe_sources.py, PLAN 2.1).

Every field name below was read from a response captured on 2026-12-15 (tests/fixtures/ats/), not typed from memory.

Contract
  fetch(ats, slug) -> FetchResult(status, jobs)
    status "found"     board exists and has jobs
           "empty"     board exists, 0 jobs
           "not_found" the ATS says there is no such board (404, or SmartRecruiters' 200 + 0 jobs, or no Personio host)
  raises FetchError for anything else (timeouts, 429/5xx, unparseable bodies). The pipeline must treat FetchError as
  "unknown", never as "all jobs closed" (D12).
"""
from __future__ import annotations

import html
import ssl
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import certifi
import requests
from requests.adapters import HTTPAdapter

from .. import config

TIMEOUT_S = 30
RETRIES = 3
SMARTRECRUITERS_MAX = 2000      # safety cap on pagination for very large employers


@dataclass
class RawJob:
    title: str
    url: str                        # the posting page at the source (unique key)
    apply_url: str | None
    location_raw: str
    description_html: str | None    # None = this list endpoint sends no description (Workable, SmartRecruiters)
    posted_raw: object              # passed to dates.parse; formats differ per ATS
    country_hints: list[str] = field(default_factory=list)   # structured country codes/names from the source
    remote_hint: str | None = None  # remote | hybrid | onsite, only when the source states it
    compensation_raw: dict | None = None
    source_meta: dict = field(default_factory=dict)


@dataclass
class FetchResult:
    status: str                     # found | empty | not_found
    jobs: list[RawJob]


class FetchError(Exception):
    pass


class _NotFound(Exception):
    pass


# One TLS context, CA bundle loaded ONCE. By default every new connection re-ran load_verify_locations, measured at
# ~1.7 s CPU each on this machine (2026-12-16 profile): subdomain ATS (Teamtailor, Recruitee, Personio) need a new
# connection per company, so one not-found candidate took 52 s. Verification is unchanged (CERT_REQUIRED + hostname).
_TLS = ssl.create_default_context(cafile=certifi.where())


class _SharedTLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = _TLS
        return super().init_poolmanager(*args, **kwargs)

    def proxy_manager_for(self, *args, **kwargs):
        kwargs["ssl_context"] = _TLS
        return super().proxy_manager_for(*args, **kwargs)

    def cert_verify(self, conn, url, verify, cert):
        super().cert_verify(conn, url, verify, cert)
        if verify is True:                      # CA already in _TLS; stop urllib3 reloading it per connection
            conn.ca_certs = None
            conn.ca_cert_dir = None


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = config.user_agent()
    adapter = _SharedTLSAdapter(pool_connections=64, pool_maxsize=16)
    s.mount("https://", adapter)
    return s


RETRIES_429 = 5                 # rate limits get more patience than other errors (Workable: 30 x 429 on 2026-12-16)
MAX_RETRY_AFTER_S = 30


def _get(s, url: str, *, allow_redirects: bool = True):
    """200 -> response; 404 -> _NotFound; 429 -> wait Retry-After (capped) and retry; else retried, then FetchError."""
    last, attempt, limited = None, 0, 0
    while True:
        try:
            r = s.get(url, timeout=TIMEOUT_S, allow_redirects=allow_redirects)
        except requests.RequestException as e:
            last, wait = f"{type(e).__name__}: {e}", 1.5 * (attempt + 1)
        else:
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                raise _NotFound(url)
            last = f"HTTP {r.status_code}"
            if r.status_code == 429 and limited < RETRIES_429:
                limited += 1
                ra = r.headers.get("Retry-After", "")
                given = float(ra) if ra.replace(".", "", 1).isdigit() else 0.0
                # "Retry-After: 0" from Workable while it kept refusing (2026-12-16) means "back off", not "now"
                wait = min(given if given > 0 else 5.0 * limited, MAX_RETRY_AFTER_S)
                time.sleep(wait)
                continue
            wait = 1.5 * (attempt + 1)
        attempt += 1
        if attempt >= RETRIES:
            raise FetchError(f"{url}: {last}")
        time.sleep(wait)


def _json(r):
    try:
        return r.json()
    except ValueError as e:
        raise FetchError(f"{r.url}: body is not JSON ({e})")


def _join(*parts) -> str:
    return " | ".join(dict.fromkeys(p.strip() for p in parts if p and str(p).strip()))


_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite", "on_site": "onsite",
              "in-office": "onsite", "inoffice": "onsite"}


def _workplace(value) -> str | None:
    """Map a source's own workplace value; unknown values stay None (never guessed)."""
    return _WORKPLACE.get(str(value).strip().lower()) if value else None


def _result(jobs: list[RawJob]) -> FetchResult:
    return FetchResult("found" if jobs else "empty", jobs)


# --- one function per ATS ------------------------------------------------------------------------------------------

def greenhouse(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"))
    jobs = []
    for j in data.get("jobs", []):
        url = j.get("absolute_url") or ""
        offices = [o.get("location") or o.get("name") for o in j.get("offices") or []]
        jobs.append(RawJob(
            title=j.get("title") or "", url=url, apply_url=url,
            location_raw=_join((j.get("location") or {}).get("name"), *offices),
            description_html=html.unescape(j.get("content") or "") or None,   # Greenhouse sends escaped HTML
            posted_raw=j.get("first_published") or j.get("updated_at"),
            source_meta={"id": j.get("id"), "company_name": j.get("company_name")},
        ))
    return _result(jobs)


def ashby(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"))
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        secondary = [x.get("location") for x in j.get("secondaryLocations") or []]
        country = (((j.get("address") or {}).get("postalAddress")) or {}).get("addressCountry")
        # workplaceType is the specific statement; isRemote alone only when workplaceType is absent
        # (OpenAI fixture: isRemote=True with workplaceType='Hybrid').
        remote = _workplace(j.get("workplaceType")) or ("remote" if j.get("isRemote") else None)
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("jobUrl") or "", apply_url=j.get("applyUrl"),
            location_raw=_join(j.get("location"), *secondary),
            description_html=j.get("descriptionHtml") or None,
            posted_raw=j.get("publishedAt"),
            country_hints=[country] if country else [],
            remote_hint=remote,
            compensation_raw=j.get("compensation"),
            source_meta={"id": j.get("id"), "employmentType": j.get("employmentType"),
                         "isRemote": j.get("isRemote"), "workplaceType": j.get("workplaceType")},
        ))
    return _result(jobs)


def _lever(host: str, slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://{host}/v0/postings/{slug}?mode=json"))
    if not isinstance(data, list):
        raise FetchError(f"lever {slug}: expected a list, got {type(data).__name__}")
    jobs = []
    for j in data:
        cat = j.get("categories") or {}
        parts = [j.get("description") or ""]
        for lst in j.get("lists") or []:
            parts.append(f"<h3>{html.escape(lst.get('text') or '')}</h3><ul>{lst.get('content') or ''}</ul>")
        parts.append(j.get("additional") or "")
        desc = "\n".join(p for p in parts if p.strip())
        jobs.append(RawJob(
            title=j.get("text") or "", url=j.get("hostedUrl") or "", apply_url=j.get("applyUrl"),
            location_raw=_join(cat.get("location"), *(cat.get("allLocations") or [])),
            description_html=desc or None,
            posted_raw=j.get("createdAt"),                      # epoch milliseconds
            country_hints=[j["country"]] if j.get("country") else [],
            remote_hint=_workplace(j.get("workplaceType")),
            compensation_raw=j.get("salaryRange"),              # absent in the fixture; mapped in 2.5 if seen
            source_meta={"id": j.get("id"), "commitment": cat.get("commitment"), "team": cat.get("team")},
        ))
    return _result(jobs)


def lever(slug: str, s) -> FetchResult:
    return _lever("api.lever.co", slug, s)


def lever_eu(slug: str, s) -> FetchResult:
    return _lever("api.eu.lever.co", slug, s)


def workable(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://apply.workable.com/api/v1/widget/accounts/{slug}"))
    jobs = []
    for j in data.get("jobs", []):
        locs = j.get("locations") or []
        loc_text = [_join(l.get("city"), l.get("region"), l.get("country")).replace(" | ", ", ") for l in locs
                    if not l.get("hidden")] or [_join(j.get("city"), j.get("state"), j.get("country")).replace(" | ", ", ")]
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("url") or j.get("shortlink") or "",
            apply_url=j.get("application_url"),
            location_raw=_join(*loc_text),
            description_html=None,                              # list endpoint has none (Finding 5); see 2.3
            posted_raw=j.get("published_on") or j.get("created_at"),
            country_hints=[l["countryCode"] for l in locs if l.get("countryCode")],
            remote_hint="remote" if j.get("telecommuting") else None,
            source_meta={"shortcode": j.get("shortcode"), "employment_type": j.get("employment_type")},
        ))
    return _result(jobs)


def recruitee(slug: str, s) -> FetchResult:
    data = _json(_get(s, f"https://{slug}.recruitee.com/api/offers/"))
    jobs = []
    for j in data.get("offers", []):
        remote = "remote" if j.get("remote") else "hybrid" if j.get("hybrid") else "onsite" if j.get("on_site") else None
        desc = "\n".join(p for p in [j.get("description") or "", j.get("requirements") or ""] if p.strip())
        jobs.append(RawJob(
            title=j.get("title") or "", url=j.get("careers_url") or "", apply_url=j.get("careers_apply_url"),
            location_raw=_join(j.get("location"), *[l.get("name") for l in j.get("locations") or []]),
            description_html=desc or None,
            posted_raw=j.get("published_at") or j.get("created_at"),
            country_hints=[j["country_code"]] if j.get("country_code") else [],
            remote_hint=remote,
            compensation_raw=j.get("salary"),
            source_meta={"id": j.get("id"), "experience_code": j.get("experience_code"),
                         "employment_type_code": j.get("employment_type_code")},
        ))
    return _result(jobs)


def personio(slug: str, s) -> FetchResult:
    """Personio hosts boards on .com or .de; a slug with neither host is not_found (2026-12-15: ottonova, adverity)."""
    for tld in ("com", "de"):
        url = f"https://{slug}.jobs.personio.{tld}/xml"
        try:
            r = s.get(url, timeout=TIMEOUT_S, allow_redirects=False)
        except requests.ConnectionError:
            continue                                            # host does not resolve on this TLD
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


def smartrecruiters(slug: str, s) -> FetchResult:
    jobs, offset, total = [], 0, None
    while offset < SMARTRECRUITERS_MAX:
        data = _json(_get(s, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={offset}"))
        total = data.get("totalFound", 0)
        for j in data.get("content", []):
            loc = j.get("location") or {}
            remote = "remote" if loc.get("remote") else "hybrid" if loc.get("hybrid") else None
            jobs.append(RawJob(
                title=(j.get("name") or "").strip(),
                url=f"https://jobs.smartrecruiters.com/{slug}/{j.get('id', '')}",   # verified 200 on 2026-12-15
                apply_url=None,                                 # only the detail endpoint has applyUrl (2.3)
                location_raw=_join(loc.get("city"), loc.get("region"), loc.get("country")),
                description_html=None,                          # list endpoint has none; detail via j["ref"] (2.3)
                posted_raw=j.get("releasedDate"),
                country_hints=[loc["country"].upper()] if loc.get("country") else [],
                remote_hint=remote,
                source_meta={"id": j.get("id"), "ref": j.get("ref"),
                             "experienceLevel": (j.get("experienceLevel") or {}).get("id")},
            ))
        offset += 100
        if offset >= total:
            break
    # SmartRecruiters answers 200 + totalFound 0 for companies that do not exist (fixture smartrecruiters_unknown)
    return FetchResult("found", jobs) if jobs else FetchResult("not_found", [])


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


# --- per-job detail (2.3) --------------------------------------------------------------------------------------------
# Workable and SmartRecruiters list endpoints carry no description. The pipeline calls fetch_detail only for NEW jobs
# already classified as data/AI, and at most DETAIL_CAP_PER_RUN times per run, so a 500-job board is not 500 requests.
# Workable's endpoint is the one its own careers pages call (v1 and v2 returned identical keys on 2026-12-15); it is
# not in Workable's public docs, so a change there degrades these jobs to "no description", never to an error page.
DETAIL_CAP_PER_RUN = 300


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


FETCHERS = {"greenhouse": greenhouse, "ashby": ashby, "lever": lever, "lever_eu": lever_eu, "workable": workable,
            "recruitee": recruitee, "personio": personio, "smartrecruiters": smartrecruiters, "teamtailor": teamtailor}


def fetch(ats: str, slug: str, s=None) -> FetchResult:
    if ats not in FETCHERS:
        raise ValueError(f"unknown ATS {ats!r}")
    try:
        return FETCHERS[ats](slug, s or session())
    except _NotFound:
        return FetchResult("not_found", [])
