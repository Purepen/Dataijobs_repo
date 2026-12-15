"""Location text -> countries, regions, remote type (PLAN 3.3, D14).

Principles
- Structured hints from the ATS (country codes, workplace type; Day 2) win over parsing text.
- Countries come from pycountry / geonamescache, plus a small alias table for spellings seen in real data.
- A city resolves to a country only when one country clearly dominates that name (largest population >= 10x the next);
  "Cambridge" (UK 146k, Canada 130k, US 110k) stays unknown, "Cambridge, ON" resolves through the province code.
- A bare "Remote" is remote with NO region: only explicit "worldwide / anywhere / global" means remote_worldwide.
  "Remote (US only)" is US remote. Unknown stays empty; it is shown as "Location not specified".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

import geonamescache
import pycountry

import html as _html

import nh3

from . import taxonomy

# --- descriptions (PLAN 3.4) ---------------------------------------------------------------------------------------
# Allow-list: structure and emphasis only. No images, iframes, styles, classes or ids: the site's own typography
# renders every posting, so one company's inline styles cannot break the page (and unvibe's single image treatment holds).
ALLOWED_TAGS = {"p", "br", "ul", "ol", "li", "strong", "b", "em", "i", "h2", "h3", "h4", "a", "blockquote"}
ALLOWED_ATTRS = {"a": {"href"}}
DROP_WITH_CONTENT = {"script", "style", "iframe", "noscript", "object", "embed", "svg", "math", "template"}
SNIPPET_MAX = 300


def clean_html(raw: str | None) -> str | None:
    """Sanitised HTML for `full` content-policy jobs. Links get rel="nofollow noopener noreferrer"."""
    if not raw or not raw.strip():
        return None
    out = nh3.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, clean_content_tags=DROP_WITH_CONTENT,
                    url_schemes={"http", "https", "mailto"}, link_rel="nofollow noopener noreferrer")
    out = re.sub(r"(<p>\s*(&nbsp;| )?\s*</p>\s*)+", "", out)          # empty paragraphs from Lever/Greenhouse
    return out.strip() or None


def snippet(raw: str | None, limit: int = SNIPPET_MAX) -> str | None:
    """Plain-text preview for `snippet` jobs: at most `limit` characters, cut on a word boundary, with an ellipsis."""
    if not raw:
        return None
    text = nh3.clean(raw, tags=set(), clean_content_tags=DROP_WITH_CONTENT)   # strip every tag, drop script bodies
    text = " ".join(_html.unescape(text).split())
    if not text:
        return None
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:-–") + "…"

CITY_DOMINANCE = 10          # chosen: largest city of that name must be 10x the next one
MIN_CITY_POP = 15000

# Spellings seen in job_search location strings (2026-12-15) that neither library resolves. Keep this short;
# add only spellings observed in real data.
ALIASES = {
    "uk": "GB", "u.k.": "GB", "england": "GB", "scotland": "GB", "wales": "GB", "northern ireland": "GB",
    "great britain": "GB", "us": "US", "u.s.": "US", "u.s.a.": "US", "usa": "US", "america": "US",
    "united states of america": "US", "uae": "AE", "holland": "NL",
    "deutschland": "DE", "allemagne": "DE", "schweiz": "CH", "suisse": "CH", "nederland": "NL", "österreich": "AT",
    "perú": "PE", "méxico": "MX", "españa": "ES", "brasil": "BR", "italia": "IT", "polska": "PL", "türkiye": "TR",
}
REGION_WORDS = {
    "emea": {"uk_eu", "africa"}, "europe": {"uk_eu"}, "eu": {"uk_eu"}, "eea": {"uk_eu"}, "dach": {"uk_eu"},
    "africa": {"africa"}, "apac": {"apac", "india"}, "asia": {"apac", "india"}, "asia pacific": {"apac", "india"},
    "americas": {"us_ca", "other"}, "north america": {"us_ca"}, "latam": {"other"}, "latin america": {"other"},
    "worldwide": {"remote_worldwide"}, "anywhere": {"remote_worldwide"}, "global": {"remote_worldwide"},
    "anywhere in the world": {"remote_worldwide"},
}
# UN M49 "Western Asia": continent AS in geonames but not Asia-Pacific for a job seeker -> "other"
WESTERN_ASIA = {"AM", "AZ", "BH", "CY", "GE", "IQ", "IL", "JO", "KW", "LB", "OM", "QA", "SA", "PS", "SY", "TR", "AE", "YE"}

REMOTE_RX = re.compile(r"\b(fully[- ])?remote(ly)?\b|\bhome[- ]?based\b|\bwork from home\b|\bwfh\b|\btelecommut\w*|"
                       r"\bhomeoffice\b|\bhome office\b|\bdistributed\b", re.I)
HYBRID_RX = re.compile(r"\bhybrid\b", re.I)
ONSITE_RX = re.compile(r"\bon[- ]?site\b|\bin[- ]office\b", re.I)
NOISE_RX = re.compile(r"\+\s*\d+\s*more\b|\b(only|based|in|within|from|the|\d+\s*more|office|hq|headquarters|"
                      r"m/w/d|f/m/d|all genders)\b", re.I)


@dataclass(frozen=True)
class Location:
    countries: list[str] = field(default_factory=list)   # ISO 3166-1 alpha-2, in order of appearance
    regions: list[str] = field(default_factory=list)     # taxonomy.REGIONS keys, taxonomy order
    remote_type: str = "unknown"                         # remote | hybrid | onsite | unknown


@lru_cache(maxsize=1)
def _geo():
    gc = geonamescache.GeonamesCache()
    countries = gc.get_countries()
    by_name = {c["name"].lower(): code for code, c in countries.items()}
    cities: dict[str, dict[str, int]] = {}
    for c in gc.get_cities().values():
        if c["population"] < MIN_CITY_POP:
            continue
        names = {c["name"]} | {a for a in c.get("alternatenames", []) if len(a) >= 4 and re.fullmatch(r"[\w .'\-]+", a)}
        for n in names:
            best = cities.setdefault(n.lower(), {})
            best[c["countrycode"]] = max(best.get(c["countrycode"], 0), c["population"])
    us_states = {s["code"]: s["name"].lower() for s in gc.get_us_states().values()}
    ca_prov = {s.code.split("-")[1]: s.name.lower() for s in pycountry.subdivisions.get(country_code="CA")}
    return countries, by_name, cities, us_states, ca_prov


def _country_by_name(name: str) -> str | None:
    n = name.strip().strip(".").lower()
    if not n:
        return None
    if n in ALIASES:
        return ALIASES[n]
    countries, by_name, *_ = _geo()
    if n in by_name:
        return by_name[n]
    try:
        return pycountry.countries.lookup(n).alpha_2
    except LookupError:
        return None


def _city(name: str) -> str | None:
    hits = _geo()[2].get(name.strip().lower())
    if not hits:
        return None
    ranked = sorted(hits.items(), key=lambda kv: -kv[1])
    if len(ranked) == 1 or ranked[0][1] >= CITY_DOMINANCE * ranked[1][1]:
        return ranked[0][0]
    return None


def resolve_country_hint(hint: str) -> str | None:
    h = (hint or "").strip()
    if len(h) == 2 and h.isalpha():
        return h.upper() if pycountry.countries.get(alpha_2=h.upper()) else None
    return _country_by_name(h)


def _region_of(cc: str) -> str:
    if cc == "IN":
        return "india"
    if cc in ("US", "CA"):
        return "us_ca"
    cont = _geo()[0].get(cc, {}).get("continentcode")
    if cont == "EU":
        return "uk_eu"
    if cont == "AF":
        return "africa"
    if cont == "OC" or (cont == "AS" and cc not in WESTERN_ASIA):
        return "apac"
    return "other"


def _segments(raw: str) -> list[list[str]]:
    """Split into location segments (| ; • newline), each into tokens (, : / parentheses " - " or and)."""
    out = []
    for seg in re.split(r"[|;•\n]", raw):
        toks = re.split(r",|:|/|\(|\)|\s[-–]\s|\s+or\s+|\s+and\s+|\s+&\s+", seg)
        toks = [t.strip(" .") for t in toks]
        out.append([t for t in toks if t])
    return out


def location(raw: str | None, country_hints=(), remote_hint: str | None = None) -> Location:
    raw = raw or ""
    _, _, _, us_states, ca_prov = _geo()
    us_state_names = {v: k for k, v in us_states.items()}
    ca_prov_names = {v: k for k, v in ca_prov.items()}

    countries: list[str] = []
    regions: set[str] = set()

    def add(cc):
        if cc and cc not in countries:
            countries.append(cc)

    for h in country_hints or ():
        add(resolve_country_hint(h))

    for seg in _segments(raw):
        for i, tok in enumerate(seg):
            low = tok.lower()
            if low in REGION_WORDS:
                regions |= REGION_WORDS[low]
                continue
            word = NOISE_RX.sub(" ", REMOTE_RX.sub(" ", HYBRID_RX.sub(" ", ONSITE_RX.sub(" ", tok))))
            word = " ".join(word.split()).strip(" -–.")
            if not word:
                continue
            wl = word.lower()
            if wl in REGION_WORDS:
                regions |= REGION_WORDS[wl]
                continue
            after_place = i > 0
            if len(word) == 2 and word.isupper():
                if word.lower() in ALIASES:                             # "Kettering, UK"
                    add(ALIASES[word.lower()])
                elif after_place and word in us_states:
                    add("US")
                elif after_place and word in ca_prov:
                    add("CA")
                elif pycountry.countries.get(alpha_2=word):
                    add(word)
                continue
            cc = _country_by_name(word)
            if cc and not (after_place and wl in us_state_names):     # "Atlanta, Georgia" is the US state
                add(cc)
                continue
            if wl in us_state_names:
                add("US")
                continue
            if wl in ca_prov_names:
                add("CA")
                continue
            add(_city(word))

    if remote_hint in ("remote", "hybrid", "onsite"):
        remote_type = remote_hint
    elif HYBRID_RX.search(raw):
        remote_type = "hybrid"
    elif REMOTE_RX.search(raw):
        remote_type = "remote"
    elif ONSITE_RX.search(raw):
        remote_type = "onsite"
    else:
        remote_type = "unknown"

    regions |= {_region_of(cc) for cc in countries}
    if remote_type != "remote":
        regions.discard("remote_worldwide")
    order = [t.key for t in taxonomy.REGIONS]
    return Location(countries, sorted(regions, key=order.index), remote_type)
