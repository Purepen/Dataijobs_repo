"""Location normaliser on real strings (PLAN 3.3). Every string is verbatim from job_search/data/jobs.db
(`SELECT location, COUNT(*) FROM jobs GROUP BY location`, 6,880 distinct, read-only, 2026-12-15);
test_strings_are_verbatim proves it. Expected values were judged one by one, not copied from output."""
import sqlite3
from pathlib import Path

import pytest

from dataijob.normalise import location, resolve_country_hint

R, H, O, U = "remote", "hybrid", "onsite", "unknown"
CASES = [
    # (raw, countries, regions, remote_type)
    ("Nigeria", ["NG"], ["africa"], U),
    ("San Francisco | Remote | Hybrid", ["US"], ["us_ca"], H),
    ("London", ["GB"], ["uk_eu"], U),
    ("Berlin", ["DE"], ["uk_eu"], U),
    ("Remote: United States", ["US"], ["us_ca"], R),
    ("Hybrid", [], [], H),
    ("Amsterdam", ["NL"], ["uk_eu"], U),
    ("Remote", [], [], R),                                          # bare Remote is NOT worldwide
    ("South San Francisco, California, USA", ["US"], ["us_ca"], U),
    ("Paris", ["FR"], ["uk_eu"], U),
    ("San Francisco, CA", ["US"], ["us_ca"], U),                   # CA = California here, not Canada
    ("Remote: Anywhere in the World", [], ["remote_worldwide"], R),
    ("San Francisco | OnSite", ["US"], ["us_ca"], O),
    ("London, United Kingdom", ["GB"], ["uk_eu"], U),
    ("Remote - USA", ["US"], ["us_ca"], R),
    ("Bengaluru, India", ["IN"], ["india"], U),
    ("Berlin, Berlin, Germany", ["DE"], ["uk_eu"], U),
    ("Singapore", ["SG"], ["apac"], U),
    ("Dublin, Ireland", ["IE"], ["uk_eu"], U),
    ("Tokyo, Japan", ["JP"], ["apac"], U),
    ("Remote | Remote", [], [], R),
    ("Toronto, Ontario, Canada", ["CA"], ["us_ca"], U),
    ("London, UK", ["GB"], ["uk_eu"], U),
    ("Bangalore, India", ["IN"], ["india"], U),
    ("United States (Remote)", ["US"], ["us_ca"], R),
    ("San Francisco, CA • New York, NY • United States", ["US"], ["us_ca"], U),
    ("McLean, Virginia", ["US"], ["us_ca"], U),
    ("Bengaluru, Karnataka,India", ["IN"], ["india"], U),
    ("Lima | pe", ["PE"], ["other"], U),
    ("Brownsville, TX", ["US"], ["us_ca"], U),
    ("Ausria, remote | Remote | Remote", [], [], R),                # typo stays unknown
    ("Odesa | onsite", [], [], O),
    ("Bern | Remote", ["CH"], ["uk_eu"], R),
    ("Den Haag, Zuid-Holland, Netherlands", ["NL"], ["uk_eu"], U),
    ("Remote: Brazil,  Mexico", ["BR", "MX"], ["other"], R),
    ("Brisbane, Queensland, Australia", ["AU"], ["apac"], U),
    ("Europe | remote", [], ["uk_eu"], R),
    ("Germany: Westhausen, Württemberg", ["DE"], ["uk_eu"], U),
    ("Cairo | eg", ["EG"], ["africa"], U),
    ("Kumasi", ["GH"], ["africa"], U),
    ("Remote- Canada ", ["CA"], ["us_ca"], R),
    ("Chennai, Chennai, Tamil Nadu, India", ["IN"], ["india"], U),
    ("Hybrid - Bangalore, India", ["IN"], ["india"], H),
    ("Remote, North America", [], ["us_ca"], R),
    ("Heerbrugg", [], [], U),                                       # town under 15k people: unknown, not guessed
    ("New York | Canada | United States | Remote | Remote", ["US", "CA"], ["us_ca"], R),
    ("Hybrid - London", ["GB"], ["uk_eu"], H),
    ("Kettering, UK | onsite", ["GB"], ["uk_eu"], O),
    ("Berlin Office", ["DE"], ["uk_eu"], U),
    ("Remote | Remote in Argentina, Brazil + 3 more", ["AR", "BR"], ["other"], R),
    ("Remote: USA, Canada, Ireland or UK only", ["US", "CA", "IE", "GB"], ["us_ca", "uk_eu"], R),
    ("Home Based - Americas; Home based - EMEA", [], ["us_ca", "uk_eu", "africa", "other"], R),
    ("Munich, Bavière, Allemagne", ["DE"], ["uk_eu"], U),
    ("Dietlikon, Zürich, Schweiz", ["CH"], ["uk_eu"], U),
    ("Kitchener, ON | Cambridge, ON | OnSite", ["CA"], ["us_ca"], O),
    ("Remote | Remote in Limassol (Estonia, Latvia + 2 more)", ["CY", "EE", "LV"], ["uk_eu"], R),
    ("Abidjan, Ivory Coast", ["CI"], ["africa"], U),
    ("New London, CT ", ["US"], ["us_ca"], U),
    ("Yangon | mm", ["MM"], ["apac"], U),
    ("Remote: EMEA", [], ["uk_eu", "africa"], R),
    ("Remote: APAC", [], ["india", "apac"], R),
    ("South Africa, Cape Town | Kenya, Nairobi | remote", ["ZA", "KE"], ["africa"], R),
    ("Munich/Berlin/Frankfurt a.M./remote", ["DE"], ["uk_eu"], R),
    ("Chicago, Illinois; Iowa; Michigan; Minnesota; Ohio; Texas", ["US"], ["us_ca"], U),
    ("Remote: EMEA,  LATAM,  Canada,  USA", ["CA", "US"], ["us_ca", "uk_eu", "africa", "other"], R),
    ("London, England, Spain", ["GB", "ES"], ["uk_eu"], U),
]


@pytest.mark.parametrize("raw,countries,regions,remote", CASES)
def test_real_locations(raw, countries, regions, remote):
    r = location(raw)
    assert (r.countries, r.regions, r.remote_type) == (countries, regions, remote), raw


def test_at_least_sixty_distinct_real_strings():
    assert len({c[0] for c in CASES}) >= 60


def test_strings_are_verbatim():
    db = Path("C:/My files/Case_studies/job_search/data/jobs.db")
    if not db.exists():
        pytest.skip("job_search DB not on this machine")
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    real = {r[0] for r in c.execute("SELECT DISTINCT location FROM jobs")}
    assert [raw for raw, *_ in CASES if raw not in real] == []


def test_structured_hints_win_over_text():
    # Lever fixture: country "SG", workplaceType hybrid; Ashby: addressCountry "United States"
    assert location("Singapore, Singapore", ["SG"], "hybrid").remote_type == "hybrid"
    assert location("", ["United States"], "remote") .regions == ["us_ca"]
    assert location("Remote", [], None).regions == []               # still not worldwide
    assert resolve_country_hint("in") == "IN" and resolve_country_hint("XX") is None


def test_onsite_text_never_claims_worldwide():
    assert "remote_worldwide" not in location("Global | onsite").regions
