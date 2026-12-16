"""Promotion rules (PLAN 6.4)."""
from dataijob.discovery.promote import decide


def r(**kw):
    base = {"status": "found", "identity": "accepted", "data_ai_yes": 0, "meta": {}}
    return {**base, **kw}


def test_active_needs_accepted_identity_and_a_data_ai_signal():
    assert decide(r(data_ai_yes=1)) == "active"
    assert decide(r(meta={"tags": ["AI"]})) == "active"
    assert decide(r()) == "watchlist"
    assert decide(r(meta={"tags": ["Data Labeling"]})) == "watchlist"      # annotation is out of scope


def test_unverified_or_missing_boards_are_never_added():
    for ident in ("needs_review", "rejected", None):
        assert decide(r(identity=ident, data_ai_yes=5)) is None
    assert decide(r(status="not_found")) is None and decide(r(status="error")) is None


def test_empty_accepted_board_is_watchlist():
    assert decide(r(status="empty", data_ai_yes=0)) == "watchlist"


def test_ai_list_companies_count_as_tagged():
    assert decide(r(meta={"ai_list": True})) == "active"
    assert decide(r(meta={"ai_list": False})) == "watchlist"
