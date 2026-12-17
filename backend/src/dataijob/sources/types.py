"""Types shared by every job source: the raw job, the fetch result, and fetch errors."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RawJob:
    title: str
    url: str                        # the posting page at the source (unique key)
    apply_url: str | None
    location_raw: str
    description_html: str | None    # None = this list endpoint sends no description (Workable, SmartRecruiters)
    posted_raw: object              # passed to dates.parse; formats differ per ATS
    country_hints: list[str] = field(default_factory=list)   # structured country codes/names from the source
    remote_hint: str | None = None  # remote | hybrid | onsite, only when the source states it
    compensation_raw: dict | None = None
    source_meta: dict = field(default_factory=dict)
    company: str | None = None      # aggregators only: the employer named on the posting
    expires_raw: object = None      # aggregators that publish an expiry (Himalayas expiryDate)

@dataclass
class FetchResult:
    status: str                     # found | empty | not_found
    jobs: list[RawJob]

class FetchError(Exception):
    pass

class _NotFound(Exception):
    pass
