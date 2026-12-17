"""Refresh loop (PLAN 5.5, D8): run the pipeline every REFRESH_HOURS, one run at a time.

A session-level Postgres advisory lock is held on a dedicated connection for the whole run, so a second worker (or a
manual run that takes the same lock) skips instead of running twice. `runs` rows record start / finish / error.
Run: python -m dataijob.pipeline.worker            (in Docker: the `worker` service)
"""
from __future__ import annotations

import time
import traceback
from datetime import datetime, timezone

import psycopg

from ..core import config, db, registry
from .run import run as pipeline_run

LOCK_KEY = 4242_0001             # arbitrary constant, unique to Dataijob's pipeline


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def run_locked(trigger: str = "scheduled") -> bool:
    """One locked run. Returns False when another run holds the lock."""
    with psycopg.connect(config.DATABASE_URL, autocommit=True) as lock_conn:
        if not lock_conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()[0]:
            print(f"{_now()} lock held by another run, skipping", flush=True)
            return False
        try:
            print(f"{_now()} run starting ({trigger})", flush=True)
            out = pipeline_run(trigger=trigger, limit=config.RUN_COMPANY_LIMIT)
            print(f"{_now()} run {out['run_id']} finished: {out['totals']}", flush=True)
        except Exception:
            print(f"{_now()} run failed:\n{traceback.format_exc()}", flush=True)
        finally:
            lock_conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK_KEY,))
    return True


def main() -> int:
    db.migrate()
    print(f"{_now()} registry: {registry.load()}", flush=True)     # clean install: companies.json -> table (12.1)
    interval = config.REFRESH_HOURS * 3600
    print(f"{_now()} worker up; refresh every {config.REFRESH_HOURS} h", flush=True)
    while True:
        run_locked()
        print(f"{_now()} sleeping {interval:.0f} s", flush=True)
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
