"""Small parsing helpers shared by the ATS modules."""
from __future__ import annotations

from ..types import FetchResult, RawJob


def _join(*parts) -> str:
    return " | ".join(dict.fromkeys(p.strip() for p in parts if p and str(p).strip()))

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite", "on_site": "onsite",
              "in-office": "onsite", "inoffice": "onsite"}

def _workplace(value) -> str | None:
    """Map a source's own workplace value; unknown values stay None (never guessed)."""
    return _WORKPLACE.get(str(value).strip().lower()) if value else None

def _result(jobs: list[RawJob]) -> FetchResult:
    return FetchResult("found" if jobs else "empty", jobs)
