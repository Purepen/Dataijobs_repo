"""Postgres access (psycopg 3) and numbered SQL migrations.

Run:  uv run python -m dataijob.core.db migrate
Migrations are backend/migrations/NNN_name.sql, applied in order, each in its own transaction, recorded in
schema_migrations. An applied file is never edited; changes go in a new file.
"""
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import config

MIGRATIONS = config.BACKEND / "migrations"


def _url() -> str:
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    return config.DATABASE_URL


@contextmanager
def connect():
    with psycopg.connect(_url(), row_factory=dict_row) as conn:
        yield conn  # commits on clean exit, rolls back on exception


def _files() -> list[Path]:
    files = sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql"))
    numbers = [f.name[:3] for f in files]
    if len(numbers) != len(set(numbers)):
        raise RuntimeError(f"duplicate migration numbers in {MIGRATIONS}")
    return files


def migrate() -> list[str]:
    applied_now = []
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                            name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())""")
        conn.commit()
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        for f in _files():
            if f.name in done:
                continue
            with conn.transaction():
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            applied_now.append(f.name)
    return applied_now


def main(argv: list[str]) -> int:
    if argv[1:] != ["migrate"]:
        print("usage: python -m dataijob.core.db migrate")
        return 2
    applied = migrate()
    print(f"applied {len(applied)} migration(s)" + (f": {', '.join(applied)}" if applied else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
