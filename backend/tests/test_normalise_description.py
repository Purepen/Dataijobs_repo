"""Description cleaning (PLAN 3.4) on every captured fixture description plus hostile input."""
import re

import pytest

from dataijob.normalise import SNIPPET_MAX, clean_html, snippet
from dataijob.sources import ats
from test_ats import CASES, FIX, Stub, fixture


def _all_fixture_descriptions():
    out = []
    for name, (fx, frag, slug) in CASES.items():
        out += [(name, j.description_html) for j in ats.fetch(name, slug, Stub({frag: fixture(fx)})).jobs if j.description_html]
    pers = ats.fetch("personio", "prewave", Stub({"prewave.jobs.personio.de/xml": (200, (FIX / "personio.xml").read_bytes())}))
    tt = ats.fetch("teamtailor", "career", Stub({"career.teamtailor.com": (200, (FIX / "teamtailor.xml").read_bytes())}))
    out += [("personio", j.description_html) for j in pers.jobs] + [("teamtailor", j.description_html) for j in tt.jobs]
    return out


DESCS = _all_fixture_descriptions()


def test_fixture_set_is_not_trivial():
    assert len(DESCS) >= 25 and len({n for n, _ in DESCS}) >= 6


@pytest.mark.parametrize("name,raw", DESCS)
def test_clean_html_on_real_descriptions(name, raw):
    out = clean_html(raw)
    assert out and len(out) > 100, name
    assert not re.search(r"<\s*(script|style|iframe|img|figure|lite-youtube)\b", out, re.I)
    assert not re.search(r"\s(on\w+|style|class|id)\s*=", out, re.I)
    for href in re.findall(r'href="([^"]*)"', out):
        assert href.startswith(("http://", "https://", "mailto:")), href


@pytest.mark.parametrize("name,raw", DESCS)
def test_snippet_on_real_descriptions(name, raw):
    s = snippet(raw)
    assert s and len(s) <= SNIPPET_MAX and "<" not in s and "&lt;" not in s
    if s.endswith("…"):
        assert not s[-2].isspace()


def test_hostile_html():
    raw = ('<p onclick="x()" style="color:red">Hi <script>alert(1)</script><a href="javascript:alert(1)">bad</a>'
           '<a href="https://example.org/job">ok</a><img src=x onerror=alert(1)><iframe src="https://evil"></iframe></p>')
    out = clean_html(raw)
    assert "script" not in out and "alert" not in out and "onclick" not in out and "style" not in out
    assert "javascript:" not in out and "<img" not in out and "iframe" not in out
    assert 'href="https://example.org/job"' in out and 'rel="nofollow noopener noreferrer"' in out


def test_snippet_cuts_on_word_boundary():
    text = "word " * 100
    s = snippet(text)
    assert len(s) <= SNIPPET_MAX and s.endswith("…") and s[:-1].endswith("word")


def test_empty_inputs():
    assert clean_html(None) is None and clean_html("  ") is None and snippet("") is None
    assert clean_html("<script>x</script>") is None
