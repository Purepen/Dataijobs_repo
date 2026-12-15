"""Structured salary only (D9). Never parsed out of description text.

Every interval/period value mapped below was observed in live responses on 2026-12-15 (PROGRESS Day 2, stage 2.5):
  Ashby summaryComponents interval   "1 YEAR" (1,213 of 1,223 Salary components), "1 HOUR" (10)
  Lever salaryRange.interval         "per-year-salary" (provectus, 3 of 32 jobs)
  Recruitee salary.period            "month" (ubimet, 8 of 9 jobs)
A value not in these tables returns None for the whole salary: an amount without a known period misleads.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

ASHBY_INTERVAL = {"1 YEAR": "year", "1 HOUR": "hour"}
LEVER_INTERVAL = {"per-year-salary": "year"}
RECRUITEE_PERIOD = {"month": "month"}

_CURRENCY = re.compile(r"^[A-Z]{3}$")


@dataclass(frozen=True)
class Salary:
    min: Decimal | None
    max: Decimal | None
    currency: str
    period: str


def _num(v) -> Decimal | None:
    if v is None or v == "":
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d if d > 0 else None


def _build(lo, hi, currency, period) -> Salary | None:
    lo, hi = _num(lo), _num(hi)
    currency = (currency or "").strip().upper()
    if period is None or not _CURRENCY.match(currency) or (lo is None and hi is None):
        return None
    if lo is not None and hi is not None and lo > hi:
        return None
    return Salary(lo, hi, currency, period)


def parse(ats: str, raw) -> Salary | None:
    if not raw or not isinstance(raw, dict):
        return None
    if ats == "ashby":
        # Component order varies (OpenAI fixture: Equity listed before Salary in 4 of 5 jobs); select by type.
        salaries = [c for c in raw.get("summaryComponents") or [] if c.get("compensationType") == "Salary"]
        if len(salaries) != 1:          # none, or several (e.g. per-location currencies): ambiguous, show nothing
            return None
        c = salaries[0]
        return _build(c.get("minValue"), c.get("maxValue"), c.get("currencyCode"), ASHBY_INTERVAL.get(c.get("interval")))
    if ats in ("lever", "lever_eu"):
        return _build(raw.get("min"), raw.get("max"), raw.get("currency"), LEVER_INTERVAL.get(raw.get("interval")))
    if ats == "recruitee":
        return _build(raw.get("min"), raw.get("max"), raw.get("currency"), RECRUITEE_PERIOD.get(raw.get("period")))
    return None
