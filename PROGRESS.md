# Build Log

Append-only. One entry per working day, written at the end of that day.

The plan and its stages are in `PLAN.md`. The rules for what counts as done are in `GUARDRAILS.md`.
**This file records only what actually happened** — including what failed.

Each entry answers, for the stages that carried real risk:

1. What was run — the literal command
2. What it output — the literal result, including counts
3. What was looked up, and where
4. What was decided rather than looked up, and why that was legitimate
5. What is still unverified

A stage that failed is recorded as failed. It does not roll forward.

## Status

Day 1 complete (2026-12-15). Next: **2.1 Port fetchers + dates**.

Waiting on the user:
- Rotate the `toapi` (ToAPIs) key at the provider and replace it in `.env` — the value there is still the one printed on 2026-12-15 (checked by substring match, value not printed).
- Create the private GitHub repo `dataijob` and share its URL; `git remote` is still empty (1.1 logged "remote pending — user").
- ~~`ANTHROPIC_API_KEY` for Day 4~~ — present in `.env` (length checked only; not yet used in a call).
- Review the golden set at 3.5.
- Adzuna / Careerjet / Jooble keys for 12.4 (optional; skipped if absent).

## Planning — 2026-12-15

Findings verified by command before writing the plan (details in PLAN.md "Findings"): job_search registry = 373
companies (not 575); Claude judge uses the personal CLI subscription; Workable list API has no descriptions;
Ashby compensation present on 907/907 OpenAI jobs; Greenhouse has no structured salary; Common Crawl CDX returned
504 three times; yc-oss list = 6,417 companies; Teamtailor guessed endpoint 404; `gh` not installed.

Unverified: Common Crawl Parquet access, any Teamtailor or Workable-detail endpoint, aggregator terms, Haiku model id.

## Day 1 — Foundation — 2026-12-15 — all 5 stages passed

**1.1 Repository — passed (remote pending — user).** `git init -b main`; first commit `c2bff2d` (plan files, `unvibe.md`,
`flyer_carousel.md`). Before committing, `git grep --cached -E 'sk-[A-Za-z0-9]{10,}|api[_-]?key…'` → no hits.
`git status --short` → empty. `git check-ignore .env` → `.env`. `git remote` → 0 remotes.
Decided: `flyer_carousel.md` committed too (plan named only `unvibe.md`); it is the user's skill doc, scanned for secrets, needed for a clean tree.

**1.2 Secrets file — passed.** `.env.example` written (names only, plus `REFRESH_HOURS=6` default).
`git ls-files | grep -c '^\.env$'` → 0; values longer than 10 chars in example → 0.
`.env` itself: user rewrote it as `toapi=` + `ANTHROPIC_API_KEY=`; I appended `POSTGRES_PASSWORD` (random, `secrets.token_urlsafe(24)`), `DATABASE_URL`, `REFRESH_HOURS=6` without printing values.

**1.3 Backend skeleton — passed.** `uv init --lib` → **src layout** `backend/src/dataijob/` (PLAN table says `backend/dataijob/`;
decided to keep uv's standard src layout — paths in PLAN read as `backend/src/dataijob/…` from here on).
Deps resolved by `uv add` (not typed): anthropic 2.21.0, fastapi 0.168.1, geonamescache 3.0.2, psycopg[binary] 3.3.10,
pycountry 26.2.16, requests 2.34.2, uvicorn 0.57.0; dev pytest 9.2.0.
`uv run python -c "import dataijob.config"` → `import ok; refresh 6.0 ; ua Dataijob-bot/0.1 ; anthropic key set: True`, exit 0.
`grep -rniE "lagos|cv_|micheal|fly\.dev" backend` (excl. .venv, uv.lock) → exit 1, no matches.

**1.4 Postgres in Compose — passed.** Found: a local PostgreSQL service (pid 6744) listens on **5432**
(`Get-NetTCPConnection`) → decided host port **5433** (bound to 127.0.0.1). Docker Desktop was not running; started it.
`pg_isready` → `/var/run/postgresql:5432 - accepting connections`; from host via `DATABASE_URL` → `PostgreSQL 17.12 (Debian 17.12-1.pgdg13+…`.

**1.5 Schema v1 — passed.** `migrations/001_init.sql` + `dataijob.db migrate`.
Run 1 → `applied 1 migration(s): 001_init.sql`; run 2 → `applied 0 migration(s)`.
Tables: companies, jobs, llm_cache, runs, schema_migrations, sources. `jobs` has every PLAN column plus two **decided** additions:
`company_name` (aggregator jobs have no registry company) and `expired_at`. Also `companies.last_job_count`,
`sources.last_job_count` for the D12 empty-200 guard, and a `discovered_via` column.
NULLS LAST probe (in a rolled-back transaction): order → `newer > older > undated`; `EXPLAIN` → `Index Only Scan using jobs_listing`.
Decided: role/seniority/region are text validated in code (single source = taxonomy.py, 3.1), not SQL CHECKs; full-text config `simple` (multilingual titles).

Still unverified: nothing in Day 1 touched a job source or the Claude API.
