"""PLAN 12.1: the registry file loads into an empty database, idempotently, without overwriting later state."""
import json

import pytest

from dataijob.core import config, db, registry

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="needs the local Postgres")
TEST_URL = (config.DATABASE_URL or "").rsplit("/", 1)[0] + "/dataijob_test"


@pytest.fixture
def empty_db(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", TEST_URL)
    db.migrate()
    with db.connect() as c:
        c.execute("TRUNCATE jobs, companies, runs RESTART IDENTITY CASCADE")
    yield
    with db.connect() as c:
        assert c.execute("SELECT current_database() AS d").fetchone()["d"] == "dataijob_test"


def test_loads_once_and_keeps_database_state(empty_db, tmp_path):
    f = tmp_path / "companies.json"
    f.write_text(json.dumps({"companies": [
        {"name": "Acme", "ats": "greenhouse", "slug": "acme", "website": "acme.ai", "status": "active", "discovered_via": "yc"},
        {"name": "Beta", "ats": "ashby", "slug": "beta", "website": None, "status": "watchlist", "discovered_via": "cc"}]}))
    assert registry.load(f) == {"in_file": 2, "inserted": 2, "in_table": 2}
    with db.connect() as c:
        c.execute("UPDATE companies SET status = 'watchlist', watchlist_reason = 'failures' WHERE slug = 'acme'")
    assert registry.load(f)["inserted"] == 0                                # idempotent
    with db.connect() as c:
        assert c.execute("SELECT status FROM companies WHERE slug = 'acme'").fetchone()["status"] == "watchlist"


def test_rejects_a_malformed_registry(empty_db, tmp_path):
    f = tmp_path / "companies.json"
    f.write_text(json.dumps({"companies": [{"name": "X", "ats": "greenhouse", "slug": "", "status": "active"}]}))
    with pytest.raises(ValueError):
        registry.load(f)


def test_the_real_registry_file_is_valid():
    rows = json.loads(registry.REGISTRY.read_text(encoding="utf-8"))["companies"]
    assert rows and all(r["name"] and r["ats"] and r["slug"] and r["status"] in registry.STATUSES for r in rows)
    assert len({(r["ats"], r["slug"]) for r in rows}) == len(rows)
