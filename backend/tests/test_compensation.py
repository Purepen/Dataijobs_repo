"""Salary extraction (PLAN 2.5, D9) against captured fixtures. Expected numbers were read from the fixture files."""
from decimal import Decimal

from dataijob.normalise import salary as compensation
from dataijob.sources import ats
from test_ats import Stub, fixture


def _jobs(ats_name, fx, frag, slug):
    return ats.fetch(ats_name, slug, Stub({frag: fixture(fx)})).jobs


def test_ashby_salary_selected_by_type_not_position():
    jobs = _jobs("ashby", "ashby", "api.ashbyhq.com", "openai")
    first = compensation.parse("ashby", jobs[0].compensation_raw)      # Salary listed first
    assert first == compensation.Salary(Decimal(207000), Decimal(285000), "USD", "year")
    second = compensation.parse("ashby", jobs[1].compensation_raw)     # Equity listed first, Salary second
    assert second == compensation.Salary(Decimal(250000), Decimal(445000), "USD", "year")
    for j in jobs:
        s = compensation.parse("ashby", j.compensation_raw)
        assert s and s.min <= s.max and len(s.currency) == 3 and s.period


def test_lever_salary_range():
    jobs = _jobs("lever", "lever_salary", "api.lever.co", "provectus")
    s = compensation.parse("lever", jobs[0].compensation_raw)
    assert s == compensation.Salary(Decimal(95000), Decimal(180000), "USD", "year")
    assert compensation.parse("lever", jobs[-1].compensation_raw) is None   # fixture job without salaryRange


def test_recruitee_monthly_strings():
    jobs = _jobs("recruitee", "recruitee_salary", "ubimet.recruitee.com", "ubimet")
    s = compensation.parse("recruitee", jobs[0].compensation_raw)
    assert s == compensation.Salary(Decimal(3500), Decimal(6000), "EUR", "month")


def test_all_null_recruitee_salary_is_none():
    jobs = _jobs("recruitee", "recruitee", "bunq.recruitee.com", "bunq")
    assert all(compensation.parse("recruitee", j.compensation_raw) is None for j in jobs)


def test_greenhouse_has_no_structured_salary():
    jobs = _jobs("greenhouse", "greenhouse", "boards-api.greenhouse.io", "databricks")
    assert all(j.compensation_raw is None for j in jobs)
    assert all(compensation.parse("greenhouse", j.compensation_raw) is None for j in jobs)


def test_unknown_interval_or_bad_values_give_none():
    base = {"compensationType": "Salary", "currencyCode": "USD", "minValue": 1, "maxValue": 2}
    assert compensation.parse("ashby", {"summaryComponents": [{**base, "interval": "1 FORTNIGHT"}]}) is None
    assert compensation.parse("ashby", {"summaryComponents": [{**base, "interval": "1 YEAR", "minValue": 9, "maxValue": 2}]}) is None
    two = [{**base, "interval": "1 YEAR"}, {**base, "interval": "1 YEAR", "currencyCode": "EUR"}]
    assert compensation.parse("ashby", {"summaryComponents": two}) is None     # ambiguous: several Salary components
    assert compensation.parse("lever", {"min": 1, "max": 2, "currency": "USD", "interval": "per-hour-wage"}) is None
    assert compensation.parse("recruitee", {"min": "1", "max": "2", "currency": "eur", "period": "year"}) is None
