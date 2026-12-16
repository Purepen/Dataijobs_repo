"""Golden set: user-reviewed labels for 300 real titles (PLAN 3.5, D15).

Skipped until every row has reviewed_by=user. Rules-only numbers are REPORTED here (no threshold, per 3.5);
the D15 thresholds (role accuracy >= 90 %, is_data_ai precision >= 95 %) apply to rules + LLM at stage 4.3.
Never edit golden labels to match the classifier (GUARDRAILS 1.4).
"""
import csv

import pytest

from dataijob.core import config, taxonomy
from dataijob.classify.rules import AMBIGUOUS, YES, classify

GOLDEN = config.DATA / "golden_titles_reviewed.csv"   # the user saved the reviewed file under this name (2026-12-15)


def load():
    with open(GOLDEN, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _reviewed_or_skip(rows):
    pending = [r["id"] for r in rows if r["reviewed_by"].strip().lower() != "user"]
    if pending:
        pytest.skip(f"golden set not reviewed yet: {len(pending)} of {len(rows)} rows lack reviewed_by=user")


def test_golden_file_shape():
    rows = load()
    assert len(rows) == 300
    assert len({r["title"] for r in rows}) == 300


def test_golden_labels_are_valid_once_reviewed():
    rows = load()
    _reviewed_or_skip(rows)
    for r in rows:
        assert r["is_data_ai"] in ("yes", "no"), r
        assert (r["role"] in taxonomy.ROLE_KEYS) if r["is_data_ai"] == "yes" else r["role"] == "", r
        assert r["seniority"] in taxonomy.SENIORITY_KEYS, r


def test_rules_only_report():
    rows = load()
    _reviewed_or_skip(rows)
    decided = [(r, classify(r["title"])) for r in rows]
    decided = [(r, c) for r, c in decided if c.is_data_ai != AMBIGUOUS]
    said_yes = [(r, c) for r, c in decided if c.is_data_ai == YES]
    precision = sum(r["is_data_ai"] == "yes" for r, _ in said_yes) / max(len(said_yes), 1)
    role_acc = sum(r["role"] == c.role for r, c in said_yes if r["is_data_ai"] == "yes") / max(
        sum(r["is_data_ai"] == "yes" for r, _ in said_yes), 1)
    sen_acc = sum(r["seniority"] == classify(r["title"]).seniority for r in rows) / len(rows)
    print(f"\nrules decided {len(decided)}/300 (ambiguous {300 - len(decided)}); "
          f"is_data_ai precision {precision:.1%}; role accuracy {role_acc:.1%}; seniority accuracy {sen_acc:.1%}")


# --- golden set v2 (PLAN 4.3b): held-out acceptance set ---------------------------------------------------------------
GOLDEN_V2 = config.DATA / "golden_v2.csv"


def test_golden_v2_shape_and_no_dev_overlap():
    from dataijob.classify.llm import norm_title
    rows = list(csv.DictReader(open(GOLDEN_V2, encoding="utf-8-sig", newline="")))
    assert len(rows) == 180
    dev = {norm_title(r["title"]) for r in load()}
    assert not [r["title"] for r in rows if norm_title(r["title"]) in dev]
    assert all(len(r["description_excerpt"]) >= 300 for r in rows)


def test_golden_v2_labels_valid_once_reviewed():
    rows = list(csv.DictReader(open(GOLDEN_V2, encoding="utf-8-sig", newline="")))
    _reviewed_or_skip(rows)
    for r in rows:
        assert r["is_data_ai"] in ("yes", "no"), r
        assert (r["role"] in taxonomy.ROLE_KEYS) if r["is_data_ai"] == "yes" else r["role"] == "", r
        assert r["seniority"] in taxonomy.SENIORITY_KEYS, r
