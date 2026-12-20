"""Settings from the environment, with .env in the repo root as a fallback (real environment variables win).

Rule (GUARDRAILS 1.2): a value that does not exist yet stays empty/None. Nothing here invents a URL, key or cap.
"""
import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent   # backend/src/dataijob (this file is in core/)
BACKEND = PACKAGE.parent.parent                    # backend/
ROOT = BACKEND.parent                              # repo root (holds .env)
DATA = BACKEND / "data"                            # versioned registry files (companies.json, golden set)


def _load_dotenv(path: Path) -> None:
    """KEY=value lines; '#' comments and blank values ignored. Same behaviour as job_search's loader."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        value = value.strip().strip("\"'")
        if sep and key and not key.startswith("#") and value:
            os.environ.setdefault(key.strip(), value)


_load_dotenv(ROOT / ".env")


def _str(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


def _num(name: str, cast, default=None):
    v = _str(name)
    return cast(v) if v is not None else default


DATABASE_URL = _str("DATABASE_URL")
ANTHROPIC_API_KEY = _str("ANTHROPIC_API_KEY")
OPENROUTER_API_KEY = _str("OPENROUTER_API_KEY")
# PLAN 13.1: providers tried in order per batch, e.g. "openrouter:nvidia/nemotron-3.5-super-vl:free,anthropic:claude-haiku-5-5".
# Unset = Claude only (the 4.x behaviour). The first ":" splits provider from model; model ids may contain ":".
LLM_CHAIN = [(p.split(":", 1)[0].strip(), p.split(":", 1)[1].strip())
             for p in (_str("LLM_CHAIN") or "").split(",") if ":" in p]
OR_DAILY_CAP = _num("OR_DAILY_CAP", int)            # OpenRouter calls per day; unset = OpenRouter refused
LLM_DAILY_CAP = _num("LLM_DAILY_CAP", int)          # None until set from the Day 4.4 estimate
REFRESH_HOURS = _num("REFRESH_HOURS", float, 6.0)   # D8: chosen default
SITE_URL = _str("SITE_URL")                         # D17: empty until a domain exists
BOT_CONTACT_URL = _str("BOT_CONTACT_URL")

ADZUNA_APP_ID = _str("ADZUNA_APP_ID")
ADZUNA_APP_KEY = _str("ADZUNA_APP_KEY")
CAREERJET_AFFID = _str("CAREERJET_AFFID")
JOOBLE_KEY = _str("JOOBLE_KEY")

INGEST_WORKERS = _num("INGEST_WORKERS", int, 6)     # job_search OOM'd a 1 GB container at 16 (2026-10-12)
# The API's database role (9.1). Default: the SELECT-only role from migration 006. Set API_DB_ROLE=- on a host whose
# managed Postgres does not allow creating roles; connections stay read-only transactions either way.
API_DB_ROLE = None if os.environ.get("API_DB_ROLE", "").strip() == "-" else (_str("API_DB_ROLE") or "dataijob_read")
RUN_COMPANY_LIMIT = _num("RUN_COMPANY_LIMIT", int)   # test knob (12.1 smoke install): fetch only the first N companies


def user_agent() -> str:
    """D17: no personal data. The contact URL is appended only when it exists."""
    ua = "Dataijob-bot/0.1"
    return f"{ua} (+{BOT_CONTACT_URL})" if BOT_CONTACT_URL else ua
