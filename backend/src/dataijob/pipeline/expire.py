"""Pipeline stage 6: expiry (5.4, D12) for sources fetched successfully this run."""
from __future__ import annotations

from datetime import datetime

from ..core import db
from .types import EXPIRE_AFTER_MISSES, RunStats


def _expire(ok_sources: list[str], stats: RunStats, started: datetime):
    """D12: only sources fetched successfully this run; missing twice in a row -> expired."""
    with db.connect() as conn:                          # source-published expiry first (Himalayas terms: remove once expired)
        for r in conn.execute("""UPDATE jobs SET status = 'expired', expired_at = %s
                                 WHERE status = 'active' AND expires_at IS NOT NULL AND expires_at < %s
                                 RETURNING source""", (started, started)).fetchall():
            stats.add(r["source"], "expired_at_source")
    if not ok_sources:
        return
    with db.connect() as conn:
        conn.execute("""UPDATE jobs SET missed_fetches = missed_fetches + 1
                        WHERE source = ANY(%s) AND status = 'active' AND last_seen < %s""", (ok_sources, started))
        rows = conn.execute("""UPDATE jobs SET status = 'expired', expired_at = %s
                               WHERE source = ANY(%s) AND status = 'active' AND missed_fetches >= %s
                               RETURNING source""", (started, ok_sources, EXPIRE_AFTER_MISSES)).fetchall()
    for r in rows:
        stats.add(r["source"], "expired")
