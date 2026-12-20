"""Pipeline stage 5: normalise and insert data/AI jobs; same company + title -> one active row (5.3)."""
from __future__ import annotations

from datetime import datetime

from .. import normalise
from ..core import dates, db
from ..normalise import salary as compensation
from .collect import parse_expiry
from .types import Candidate, RunStats, group_key, listed_at, merge_locations


def _store(candidates: list[Candidate], stats: RunStats, started: datetime):
    with db.connect() as conn:
        for c in candidates:
            source = c.source_key or f"{c.ats}:{c.slug}"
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
            twin = conn.execute("""SELECT id, location_raw, countries, regions, content_policy FROM jobs
                                   WHERE group_key = %s AND status = 'active' ORDER BY id LIMIT 1""", (gk,)).fetchone()
            # 8.3: the company's own board wins. A new ATS job whose twin is an aggregator snippet becomes the active
            # row and the aggregator row is demoted (below); an aggregator job never displaces an existing row.
            promote_over = twin if (twin and c.content_policy == "full" and twin["content_policy"] == "snippet") else None
            if promote_over:
                twin = None
            row = dict(source=source, external_url=c.list_url, apply_url=j.apply_url or c.list_url,
                       company_id=c.company_id, company_name=c.company_name, title=j.title.strip()[:300],
                       description=(normalise.snippet(j.description_html) if c.content_policy == "snippet"
                                    else normalise.clean_html(j.description_html)),
                       content_policy=c.content_policy, expires_at=parse_expiry(j.expires_raw),
                       location_raw=(j.location_raw or "")[:300], countries=loc.countries, regions=loc.regions,
                       remote_type=loc.remote_type, salary_min=sal.min if sal else None,
                       salary_max=sal.max if sal else None, salary_currency=sal.currency if sal else None,
                       salary_period=sal.period if sal else None, role=c.label.role, seniority=c.seniority,
                       classified_by=c.label.source, posted_at=posted, first_seen=started, last_seen=started,
                       listed_at=listed_at(posted, started, c.first_fetch), group_key=gk,
                       status="duplicate" if twin else "active", dup_of=twin["id"] if twin else None)
            cols = ", ".join(row)
            new_id = conn.execute(f"INSERT INTO jobs ({cols}) VALUES ({', '.join(['%s'] * len(row))}) "
                                  f"ON CONFLICT (external_url) DO NOTHING RETURNING id", list(row.values())).fetchone()
            if new_id is None and j.apply_url:
                # 14.2: a known job keeps its row, but its apply link follows the source, so a better link (e.g. the
                # Greenhouse embed form) reaches jobs stored before. Only when the source gave one: SmartRecruiters
                # lists carry none, and their detail-fetched link must not be overwritten by the posting URL.
                conn.execute("UPDATE jobs SET apply_url = %s WHERE external_url = %s AND apply_url IS DISTINCT FROM %s",
                             (j.apply_url, c.list_url, j.apply_url))
            if promote_over and new_id:
                conn.execute("""UPDATE jobs SET status = 'duplicate', dup_of = %s WHERE id = %s OR dup_of = %s""",
                             (new_id["id"], promote_over["id"], promote_over["id"]))
                conn.execute("""UPDATE jobs SET location_raw = %s,
                                  countries = ARRAY(SELECT DISTINCT unnest(countries || %s::text[])),
                                  regions = ARRAY(SELECT DISTINCT unnest(regions || %s::text[])) WHERE id = %s""",
                             (merge_locations(j.location_raw, promote_over["location_raw"]), promote_over["countries"],
                              promote_over["regions"], new_id["id"]))
                stats.add(source, "replaced_aggregator_copy")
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
