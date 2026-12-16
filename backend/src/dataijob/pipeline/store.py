"""Pipeline stage 5: normalise and insert data/AI jobs; same company + title -> one active row (5.3)."""
from __future__ import annotations

from datetime import datetime

from .. import normalise
from ..core import dates, db
from ..normalise import salary as compensation
from .types import Candidate, RunStats, group_key, listed_at, merge_locations


def _store(candidates: list[Candidate], stats: RunStats, started: datetime):
    with db.connect() as conn:
        for c in candidates:
            source = f"{c.ats}:{c.slug}"
            if c.label is None:
                continue
            if not c.label.is_data_ai:
                stats.add(source, "not_data_ai")
                continue
            j = c.raw
            loc = normalise.location(j.location_raw, j.country_hints, j.remote_hint)
            sal = compensation.parse(c.ats, j.compensation_raw)
            posted_s = dates.parse(j.posted_raw)
            posted = datetime.fromisoformat(posted_s) if posted_s else None
            gk = group_key(c.company_name, j.title)
            twin = conn.execute("""SELECT id, location_raw, countries, regions FROM jobs
                                   WHERE group_key = %s AND status = 'active' ORDER BY id LIMIT 1""", (gk,)).fetchone()
            row = dict(source=source, external_url=c.list_url, apply_url=j.apply_url or c.list_url,
                       company_id=c.company_id, company_name=c.company_name, title=j.title.strip()[:300],
                       description=normalise.clean_html(j.description_html), content_policy="full",
                       location_raw=(j.location_raw or "")[:300], countries=loc.countries, regions=loc.regions,
                       remote_type=loc.remote_type, salary_min=sal.min if sal else None,
                       salary_max=sal.max if sal else None, salary_currency=sal.currency if sal else None,
                       salary_period=sal.period if sal else None, role=c.label.role, seniority=c.seniority,
                       classified_by=c.label.source, posted_at=posted, first_seen=started, last_seen=started,
                       listed_at=listed_at(posted, started, c.first_fetch), group_key=gk,
                       status="duplicate" if twin else "active", dup_of=twin["id"] if twin else None)
            cols = ", ".join(row)
            conn.execute(f"INSERT INTO jobs ({cols}) VALUES ({', '.join(['%s'] * len(row))}) "
                         f"ON CONFLICT (external_url) DO NOTHING", list(row.values()))
            if twin:
                conn.execute("""UPDATE jobs SET location_raw = %s,
                                  countries = ARRAY(SELECT DISTINCT unnest(countries || %s::text[])),
                                  regions = ARRAY(SELECT DISTINCT unnest(regions || %s::text[]))
                                WHERE id = %s""",
                             (merge_locations(twin["location_raw"], j.location_raw), loc.countries, loc.regions,
                              twin["id"]))
                stats.add(source, "duplicates")
            else:
                stats.add(source, "stored")
