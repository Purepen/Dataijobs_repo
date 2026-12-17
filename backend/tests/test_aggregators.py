"""Aggregator fetchers (PLAN 8.2) against responses captured 2026-12-17."""
import json
from pathlib import Path

from dataijob.core import dates
import importlib

from dataijob.sources.aggregators import AGGREGATORS

H = importlib.import_module("dataijob.sources.aggregators.himalayas")   # the module, not the same-named function
from test_ats import Stub

FIX = Path(__file__).parent / "fixtures" / "aggregators"


def body(name):
    return json.dumps(json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))["body"]).encode()


def test_only_terms_approved_sources_are_registered():
    assert set(AGGREGATORS) == {"himalayas", "remoteok"}          # aggregator_terms.md: allow


def test_himalayas_fixture(monkeypatch):
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    page = json.loads(body("himalayas"))
    page["nextCursor"] = None                                     # the fixture is one page
    res = AGGREGATORS["himalayas"](Stub({"himalayas.app/jobs/api": (200, json.dumps(page).encode())}))
    assert res.status == "found" and len(res.jobs) == 5
    for j in res.jobs:
        assert j.title and j.company and j.url.startswith("https://himalayas.app/")
        assert j.remote_hint == "remote" and dates.parse(j.posted_raw) and j.expires_raw


def test_remoteok_skips_legal_element_and_links_to_remoteok():
    res = AGGREGATORS["remoteok"](Stub({"remoteok.com/api": (200, body("remoteok"))}))
    assert res.status == "found" and len(res.jobs) == 5
    for j in res.jobs:
        assert j.url.lower().startswith("https://remoteok.com/") and j.apply_url == j.url
        assert j.company and dates.parse(j.posted_raw)


def test_remoteok_shape_change_is_an_error_not_empty():
    import pytest
    from dataijob.sources.types import FetchError
    with pytest.raises(FetchError):
        AGGREGATORS["remoteok"](Stub({"remoteok.com/api": (200, b'[{"id": 1}]')}))
