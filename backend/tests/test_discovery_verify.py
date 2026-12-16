"""Identity check (PLAN 6.3). The five wrong matches from job_search (build_config.py excluded_wrong_matches) are a
permanent regression test. Board names were fetched live on 2026-12-16: greenhouse/grey -> 'GREY ',
greenhouse/remote -> 'General Assembly Remote Jobs ', greenhouse/celonis -> 'Celonis', greenhouse/carbon -> 404
(gone; job_search recorded it as Carbon, Inc.), lever/copia -> no board name, 3 jobs, no links in descriptions."""
import pytest

from dataijob.discovery.verify import distinctive, registrable, verify

WRONG = [  # (candidate name as in job_search, board_name, evidence)
    ("Make", "Celonis", []),                                 # matched via the slug hint 'celonis'
    ("Remote", "General Assembly Remote Jobs ", []),
    ("Grey", "GREY ", []),
    ("Carbon", None, []),
    ("Copia", None, ["Engineering Manager: Applied AI"]),
]


@pytest.mark.parametrize("name,board,evidence", WRONG)
def test_known_wrong_matches_are_never_accepted(name, board, evidence):
    decision, reason = verify(name, None, board, evidence)
    assert decision in ("rejected", "needs_review"), reason


def test_domain_evidence_accepts_even_a_short_name():
    assert verify("Grey", "https://grey.co", "GREY ", ["https://grey.co/careers/123"])[0] == "accepted"
    assert verify("Grey", "https://grey.co", "GREY ", ["https://greyfinance.com/x", "https://agrey.co/y"])[0] == "needs_review"


def test_distinctive_board_name_match_is_accepted():
    assert verify("Hugging Face", None, "Hugging Face", [])[0] == "accepted"
    assert verify("Databricks", None, "Databricks", [])[0] == "accepted"
    assert verify("Databricks", None, "Snowflake", [])[0] == "rejected"


def test_no_name_board_needs_postings_mentioning_a_distinctive_name():
    texts = ["About Databricks: we ...", "Databricks is the data and AI company", "unrelated"]
    assert verify("Databricks", None, None, texts)[0] == "accepted"
    assert verify("Databricks", None, None, texts[:1])[0] == "needs_review"


def test_registrable_and_distinctive():
    assert registrable("https://www.acme.ai/about") == "acme.ai"
    assert registrable("careers.bunq.com") == "bunq.com"
    assert registrable("https://acme.co.uk") == "acme.co.uk"
    assert registrable("") is None
    assert not distinctive("Grey") and not distinctive("Remote Inc") and distinctive("Hugging Face")
