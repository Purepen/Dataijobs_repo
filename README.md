# Dataijob

A job site for data and AI roles. It reads jobs straight from companies' own career boards (Greenhouse, Ashby,
Lever, Workable, SmartRecruiters, Recruitee, Personio, Teamtailor) and from job boards whose terms allow reuse
(Himalayas, Remote OK). A worker refreshes them every 30 minutes, keeps only data and AI jobs, and closes jobs that
disappear. The website lists them newest first.

```
Dataijob/
  backend/     Python: ingestion pipeline, company discovery, public API, database migrations, tests
  frontend/    Next.js website: pages, components, design tokens, browser tests
  docker-compose.yml   postgres, worker, api, frontend
  PLAN.md  GUARDRAILS.md  PROGRESS.md   build plan, rules, and log
```

## Run it

You need **Docker Desktop**, running. Nothing else is required to run the site.

1. Copy the settings template and fill it in:

   ```
   cp .env.example .env
   ```

   | Setting | What to put |
   |---|---|
   | `POSTGRES_PASSWORD` | Any strong password for the local database |
   | `DATABASE_URL` | `postgresql://dataijob:<the same password>@127.0.0.1:5433/dataijob` (used when you run Python on your machine; containers use their own) |
   | `ANTHROPIC_API_KEY` | A Claude API key. Used only for job titles the rules cannot decide |
   | `LLM_DAILY_CAP` | `3500` (the code refuses to call Claude without a cap) |
   | `REFRESH_HOURS` | `0.5` = refresh every 30 minutes |
   | `SITE_URL` | Leave empty until you have a domain (then e.g. `https://example.com`). The sitemap and canonical links switch on only when it is set |

2. Start everything:

   ```
   docker compose up -d --build
   ```

   What happens: the database starts; the worker applies migrations, loads the company list
   (`backend/data/companies.json`, about 11,000 companies, 2,700 active), then runs the first refresh. The first
   refresh of all active companies takes 30–60 minutes. Jobs appear on the site as soon as it finishes.

3. Open **http://localhost:3000**. The API is at http://localhost:8000 (try `/meta` or `/docs`).

Check progress with `docker compose logs -f worker`. Stop with `docker compose stop`; start again with
`docker compose start`.

To try it quickly on a small set first, start with `RUN_COMPANY_LIMIT=15 docker compose up -d --build`: each
refresh then reads only the first 15 companies. Remove the setting for real use.

## Configure

All settings live in `.env` (template: `.env.example`). After changing one, apply it with
`docker compose up -d` (Compose recreates only the services whose settings changed).

- **Refresh interval**: `REFRESH_HOURS`. The worker waits this long after each run *ends*, so runs never overlap.
- **Ports**: `PG_PORT`, `API_PORT`, `WEB_PORT` (defaults 5433, 8000, 3000), for running a second copy.
- **Domain**: set `SITE_URL` when the site has a public address, then `docker compose up -d --build frontend`.

## Rotate keys

1. Create the new key at the provider (Anthropic console for `ANTHROPIC_API_KEY`).
2. Replace the value in `.env`. Never commit `.env`; it is git-ignored.
3. `docker compose up -d` to recreate the worker and api with the new value.
4. Revoke the old key at the provider.
5. Check: `docker compose logs --tail 50 worker` shows the next run finishing without errors.

## Add a company

Companies are found automatically (Day 6–7 discovery), but you can add one by hand:

1. Find its job board: the address of its careers page usually shows the system and the board name, for example
   `job-boards.greenhouse.io/acme` → system `greenhouse`, slug `acme`.
2. Add a row to `backend/data/companies.json`:
   `{"name": "Acme", "ats": "greenhouse", "slug": "acme", "website": "acme.com", "status": "active", "discovered_via": "manual"}`
3. Load it: `docker compose up -d --build worker` (the file is copied into the worker image, and the worker loads
   new rows at start-up), or from `backend/`: `uv run python -m dataijob.core.registry load`.

Systems supported: `greenhouse`, `ashby`, `lever`, `lever_eu`, `workable`, `smartrecruiters`, `recruitee`,
`personio`, `teamtailor`. A company whose board fails 5 runs in a row moves to the watchlist and is retried daily.

## Add a job source

Only add a job board whose terms allow showing its jobs on another site.

1. Read its terms and add an entry to `backend/data/aggregator_terms.md`: the URL, the exact sentence about reuse,
   and a decision (`allow` / `deny`). No `allow`, no source.
2. Record a real response as a test fixture in `backend/tests/fixtures/`.
3. Write `backend/src/dataijob/sources/aggregators/<name>.py` (copy `himalayas.py` as the pattern) and register it
   in `aggregators/__init__.py`.
4. Add a row to the `sources` table in a new migration (`backend/migrations/NNN_<name>.sql`) with
   `content_policy 'snippet'`, the attribution text, and `enabled true` only if the terms allow it.
5. Add a test in `backend/tests/test_aggregators.py`; run the tests (below).

Adzuna, Careerjet and Jooble need API keys (`ADZUNA_APP_ID` + `ADZUNA_APP_KEY`, `CAREERJET_AFFID`, `JOOBLE_KEY`).
Without a key the run logs `aggregator <name> skipped: no key` and carries on. They are built only once a key
exists and their terms are reviewed.

## Backups

```
bash backend/scripts/backup.sh          # dump into backend/backups/ (keeps the newest 14)
bash backend/scripts/restore_drill.sh   # restore the newest dump into a scratch database and compare counts
```

## Develop

Backend (needs [uv](https://docs.astral.sh/uv/) and Python 3.12), from `backend/`:

```
uv run pytest -q                                   # tests (they use a separate database, dataijob_test)
uv run python -m dataijob.core.db migrate          # apply migrations
uv run python -m dataijob.pipeline --once          # one refresh by hand
uv run python -m dataijob.discovery.logos          # fetch company logos
uvicorn dataijob.api.app:app --port 8000           # API on its own (via uv run)
```

Frontend (needs Node 24), from `frontend/`:

```
npm ci
API_URL=http://127.0.0.1:8000 npm run build && npm run start   # site on http://localhost:3000
npx playwright test                                            # browser tests (site and API running)
node scripts/contrast.mjs                                      # colour contrast check
```

Design rules for the website are in `frontend/DESIGN.md`.
