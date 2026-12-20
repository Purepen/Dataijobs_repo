# Dataijob — plan and stages

Single source of truth for the build.
Rules of conduct live in `GUARDRAILS.md`. The log lives in `PROGRESS.md`.
Website design follows the **unvibe skill** (load it with the Skill tool before any UI work; D19). `unvibe.md` in this
folder is a reference copy; if the two differ, the skill wins.

## Cold start

If this session has no context, paste this and stop:

    Read c:\My files\Case_studies\Dataijob\PLAN.md and GUARDRAILS.md.
    Dataijob is a public website listing data & AI jobs worldwide, refreshed
    automatically every REFRESH_HOURS (default 6), newest first. Python
    (FastAPI + ingestion pipeline + Postgres) in backend/, Next.js in frontend/,
    run locally with Docker Compose. Job data comes from company ATS feeds
    (Greenhouse, Ashby, Lever, Workable, Recruitee, Personio, SmartRecruiters)
    and aggregator APIs; the company registry is backend/data/companies.json.
    It was seeded from c:\My files\Case_studies\job_search, which must not be
    modified. Nothing personal (CV, .env, outreach, tailoring) is copied.
    Any work in frontend/ starts by loading the unvibe skill (design authority).
    Work order (D20, 2026-12-17): chronological -- finish Day 7, then 8, 9,
    10, 11, 12 (7R refactor already done). Long network jobs run in
    time-boxed chunks (D21) when the laptop is on power. If the user writes "@pause@": stop everything at once, keep
    state consistent, log it, start nothing new.
    Read the HANDOFF section at the top of PROGRESS.md first (state,
    commands, machine quirks, open items). Then tell me which stage is
    next and whether any stage is recorded as failed, then stop.

## Context

Dataijob is a monetisable job site for data & AI roles, all regions. It reuses the ingestion code of `job_search`
(a personal job-hunt tool: ~575 probed companies, 14 aggregators, SQLite, a Claude judge) and turns it into a public
product: many more companies, Postgres, a role taxonomy, a professional SSR website indexed by Google for Jobs.

**Cannot be violated:** every job shown links to a real, live posting, with data the source actually provided.
No invented salaries, locations, dates or descriptions. An empty field is shown as empty.

**Goal:** steps 1–5 agreed on 2026-12-15 — company registry, ingestion pipeline, keyless aggregators, public website
with SEO — running locally end to end, hosting-agnostic. Keyed aggregators (Adzuna, Careerjet, Jooble) are the
final day, gated on the user's keys. Monetisation, email alerts, accounts and hosting are out of scope.

**Findings that shape the plan** (all observed on 2026-12-14/15 by running commands):

1. `job_search/sources/job_sources.json` holds **373** companies (300 active, 73 watchlist), not 575. The 575 is the
   row count of `verified_companies.csv` (305 found, 195 not_found, 73 empty, 2 error). ATS split of the 373:
   Ashby 141, Greenhouse 120, Workable 58, Lever 24, Personio 18, SmartRecruiters 10, Recruitee 2. → Day 5 seeds 373.
2. `job_search/app/claude_judge.py` runs `claude -p` on the user's **personal Pro subscription**. Not usable for a
   public production service. → Day 4 uses the Anthropic API with an API key; only the lean-call ideas carry over.
3. Both probe scripts send a User-Agent containing the user's personal portfolio URL. → replaced on Day 2.
4. Posting dates are often missing. In `job_search/data/jobs.db` (35,809 rows, 2026-10-03 → 10-22), `posted_at` is
   NULL for 2,917/14,540 Greenhouse, 1,649/8,752 Ashby, 2,739/4,104 Arbeitnow, 571/769 Himalayas rows.
   → "Newest first" cannot sort on `posted_at` alone (decision D7).
5. The Workable widget API returns **no description field** (`starling-bank`, 19 keys, none a description).
   → full-description policy needs a per-job call or Workable falls back to snippet + link (Day 2.3).
6. Greenhouse `content=true` returns descriptions (Databricks: 791 jobs) but **no structured salary** (only `metadata`).
   Ashby with `includeCompensation=true` returned a `compensation` key on 907/907 OpenAI jobs. → salary comes from
   structured fields only (decision D9); Greenhouse jobs mostly show "Salary not stated".
7. Common Crawl index: `collinfo.json` lists 130 crawls (latest `CC-MAIN-2026-47`), but every CDX query for ATS
   domains returned **504 Gateway Time-out** (3 attempts, ~14 s each). → Day 6 uses the columnar (Parquet) index,
   not the CDX API, and is listed as a likely failure.
8. The community list `yc-oss.github.io/api/companies/all.json` returned **6,417** YC companies with `website`,
   `industry`, `tags`, `all_locations`. It is community-maintained, not an official YC API.
9. Teamtailor: a guessed `{slug}.teamtailor.com/jobs.rss` returned 404. No public Teamtailor endpoint is verified.
   → Day 2.4 verifies one or drops Teamtailor; it is not assumed.
10. `job_search` has reusable, tested pieces: `app/dates.py` (multi-format date parsing, with `tests/test_dates.py`),
    `app/dupes.py` (company+title grouping, `tests/test_dupes.py`), the 7 ATS fetchers in `sources/probe_sources.py`,
    14 aggregator fetchers in `sources/probe_aggregators.py` (README says 13; the config lists 14).
11. Tooling on this machine: Python 3.12.10, uv 0.9.25, Node 24.12.0, npm 11.18.0, Docker 28.1.1, Compose 2.35.1,
    git 2.51.0, psql 17.0. **`gh` is not installed** → the GitHub repo is created by the user (Day 1.1).
12. `Dataijob/.env` exists but is not `KEY=value` format and holds a secret that was printed in a session on
    2026-12-15. → rotate it; Day 1.2 rewrites `.env` from `.env.example`.

## Conventions

### Layout

Two apps side by side in one repository (user, 2026-12-18: the frontend must be visible as its own folder):

```
Dataijob/
  backend/     Python: ingestion pipeline, company discovery, public API (FastAPI), Postgres migrations, tests
  frontend/    Next.js website (pages, components, design tokens, Playwright tests)
  docker-compose.yml   postgres, worker, api (frontend service in 12.1)
  PLAN.md  GUARDRAILS.md  PROGRESS.md
```

Backend code lives under `backend/src/dataijob/` (uv src layout), one package per responsibility (D22, Day 7R; the
temporary alias modules from 7R were removed 2026-12-18):

| Package / module | Purpose | Stage |
|---|---|---|
| `core/config.py`, `core/db.py`, `core/dates.py`, `core/taxonomy.py` | Settings, Postgres + migrations, date parsing, role/seniority/region vocabularies | 1.3, 1.5, 2.1, 3.1 |
| `sources/http.py`, `sources/types.py` | Shared HTTP session (one TLS context, 429 handling), `RawJob`, `FetchResult`, errors | 2.1, 6.x |
| `sources/ats/<vendor>.py`, `sources/ats/__init__.py` | One module per ATS (greenhouse, ashby, lever, workable, recruitee, personio, smartrecruiters, teamtailor) + `fetch`, `fetch_detail` | 2.1–2.4 |
| `sources/aggregators/` | Aggregator fetchers (terms-gated) | 8.x, 12.x |
| `normalise/location.py`, `normalise/description.py`, `normalise/salary.py` | Countries/regions/remote; HTML cleaning, snippets, role excerpt; structured salary | 2.5, 3.3–3.4 |
| `classify/rules.py`, `classify/prompts.py`, `classify/llm.py`, `classify/ledger.py` | Title rules; Claude prompts; Claude calls + cache; usage ledger and cap | 3.2, 4.x |
| `pipeline/collect.py`, `label.py`, `store.py`, `expire.py`, `run.py`, `worker.py` | One ingestion stage per module; the run; the refresh loop | 5.x |
| `discovery/candidates.py`, `pacing.py`, `probe.py`, `verify.py`, `promote.py`, `reverify.py`, `common_crawl.py`, `lists.py` | Company discovery | 6.x–7.x |
| `api/app.py` | Public read-only FastAPI | 9.x |
| `backend/migrations/`, `backend/tests/`, `backend/scripts/` | SQL migrations; pytest suite; one-off scripts (golden sets, reports) | — |
| `backend/data/companies.json` | Company registry (versioned in git) | 6.1 |
| `frontend/src/app/` | Pages (App Router) and `globals.css` design tokens | 10.x–11.x |
| `frontend/src/components/`, `frontend/src/lib/` | UI components; API client, filters, formatting, taxonomy | 10.x |
| `frontend/tests/`, `frontend/scripts/` | Playwright tests; contrast check | 10.x |

Entry points: `python -m dataijob.core.db migrate`, `python -m dataijob.pipeline --once`,
`python -m dataijob.pipeline.worker`, `python -m dataijob.core.taxonomy --export`, `python -m dataijob.discovery.<probe|reverify|promote|common_crawl>`,
`uvicorn dataijob.api.app:app`; in `frontend/`: `npm run build`, `npm run start`, `npx playwright test`.

### Must not be edited
- Anything in `c:\My files\Case_studies\job_search` — read and copy from it only. It is the user's live personal tool.
- `unvibe.md`, `flyer_carousel.md` — the user's documents. Not planning docs; leave in place.

### Reused, not rewritten
- `dates.parse` and its tests; `dupes.group_key` / `merge_locations` and their tests (adapted to Postgres).
- The 7 ATS fetchers' URL patterns and field mappings; the aggregator fetchers that pass the terms review.
- `job_search/sources/job_sources.json` (373 companies) as the registry seed, minus the 5 `excluded_wrong_matches`.
- The lean-call discipline of `claude_judge.py` (token ceiling per call, daily cap, fail loudly), on the API.

### Not reused
`cv_doc`, `tailor`, `outreach`, `notify`, `ledger`'s CV logic, `jev`, `judge` prompts, `eligibility` (visa tiers),
`rules.EXCLUDE_TITLE` (it excludes juniors/interns — Dataijob lists them), `idle`, `auth`, `admin`, the dashboard.

### Run commands
- Backend tests: `cd backend && uv run pytest -q`
- Stack: `docker compose up -d --build` · logs: `docker compose logs -f worker`
- One pipeline run: `docker compose run --rm worker python -m dataijob.pipeline --once`
- Web: `cd web && npm run dev` (dev) · `npm run build` (must pass before a stage that touches frontend/ is done)
- Windows note: use the Bash tool with forward slashes; paths contain a space (`My files`) — always quote.

### Version control
Local git from Day 1.1; remote is a private GitHub repo the user creates. Commit at the end of each green stage.
`.env`, `backend/data/*.db`, `node_modules/`, `.next/` are gitignored from the first commit.

### Decisions made, not to be re-litigated mid-build

| # | Decision | Value | Why |
|---|---|---|---|
| D1 | Regions | Remote worldwide, US+Canada, UK+EU, Africa/India/APAC | User, 2026-12-15 |
| D2 | Stack | FastAPI + Postgres 17 + Next.js (SSR) | User; Postgres 17 matches local psql |
| D3 | Hosting | Undecided; Docker Compose locally, no provider-specific code | User |
| D4 | LLM | Anthropic API, Haiku tier; model id read from the claude-api skill at Day 4.1, never typed from memory | User chose Claude; Finding 2 rules out the CLI |
| D5 | Taxonomy | Data Analyst, BI/Analytics Engineer, Data Scientist, Data Engineer, ML Engineer, AI/LLM Engineer, MLOps/ML Platform, Research Scientist, Data/AI Product Manager, Data/AI Leadership | User |
| D6 | Seniority | intern, junior, mid, senior, lead+ ; unknown allowed | User; "unknown" because many titles carry none |
| D7 | Sort order | `listed_at DESC` where `listed_at` = `posted_at` capped at `first_seen`, or `first_seen` if no `posted_at`; jobs from a company's **first** fetch with no `posted_at` get `listed_at = NULL` and sort after dated jobs | Finding 4; stops a new company's old backlog landing on top |
| D8 | Refresh | `REFRESH_HOURS` env, default 6; **set to 0.5 (30 min) in .env by the user, 2026-12-18**; the worker sleeps that long after each run ends, so runs never overlap; one run at a time (Postgres advisory lock) | User asked "every X hrs"; 6 is a chosen default |
| D9 | Salary | Structured source fields only (e.g. Ashby `compensation`, Adzuna `salary_min/max`); never parsed out of prose at launch | Finding 6; prose parsing invents ranges |
| D10 | Content policy | `content_policy` per source: `full` (company ATS) or `snippet` (aggregators, ≤ 300 chars + link). Workable is `full` only if 2.3 verifies a description endpoint | User: mixed by source |
| D11 | Google for Jobs | `JobPosting` JSON-LD only on `full` jobs that are active; removed when expired | Markup on thin snippet pages risks a manual action |
| D12 | Expiry | Job expires when absent from **2 consecutive successful** fetches of its source; a failed or empty-when-previously-non-empty fetch expires nothing | One bad fetch must not wipe a company |
| D13 | Search | Postgres full-text (`tsvector` + GIN) and `pg_trgm` for company names | No extra service; hosting-agnostic |
| D14 | Country data | `pycountry` (+ `geonamescache` for city→country); unknown → NULL, shown as "Location not specified" | Hand-typed country lists drift and guess |
| D15 | Classifier bar | Rules + LLM must reach ≥ 90 % role accuracy and ≥ 95 % precision on "is data/AI" against the user-reviewed golden set | Chosen, not derived; fixed now so it is not moved later |
| D15b | Classifier bar (replaces D15, 2026-12-16) | Recall-first at the user's request: recall ≥ 90 %, role accuracy ≥ 90 %, precision floor ≥ 80 %. First run not met (v3: 86.9 % / 87.7 % / 90.1 %); 2026-12-17 retest with role-heading excerpts: recall 90.5 %, precision 92.7 %, role 89.5 % (one job short) — closed under the user's "do what is reasonably okay"; labels are Claude's | User: "recall is more important to me than precision… lets move ahead". Thresholds chosen by Claude before the run |
| D16 | Registry target | 3,000 companies is the **aim**, not a check. The check is the computed count, reported as-is | Findings 7–8: reachable count unknown until probed |
| D17 | User-Agent | `Dataijob-bot/0.1 (+https://<domain>/about/bot)` with the domain left as an env var; empty until a domain exists | Finding 3; no personal data |
| D18 | Teamtailor | Included only if 2.4 verifies a public endpoint on ≥ 2 real customers — **verified 2026-12-15**: `{slug}.teamtailor.com/jobs.rss` on tibber, backtick, career; included | Finding 9 |
| D19 | Design authority | The unvibe skill, loaded at the start of every session that touches `frontend/`. Order: user's brief ("very professional, updates itself, newest on top") > its 11 house rules > its principles > its finish defaults | User, 2026-12-15 |
| D20 | Work order | Chronological, with the rest of Day 7 **deferred** (user, 2026-12-17 "shall we move to stage 8?"): Day 8 now; 7.3 list chunks, the CC Workable remainder (slow, 4 s gap) and 7.4 run when on power, 7.4 after Day 8 so the region report includes aggregator jobs; then 9 → 10 → 11 → 12 | User, 2026-12-17: "continue with day 7 and follow the chronological order" (replaces the 2026-12-16 order 7R → 9 → 10 → 11) |
| D21 | Long network jobs | Time-boxed chunks (`--max-minutes`, default 20), one network-heavy job at a time, resumable; "@pause@" stops everything | User, 2026-12-16; two parallel probes tripped Personio/Teamtailor |
| D22 | Backend package layout | Responsibilities split into packages `core`, `sources`, `normalise`, `classify`, `pipeline`, `discovery` (layout table). Old `python -m` entry points keep working | User asked to remediate the monolithic modules, 2026-12-16; done before Day 9 so the API imports the final layout once |

## How a stage works

Each stage has **Do**, **Check**, and where there is a real trap, **Watch**.
A stage is **done** when its Check was run and observed to pass — not when the code looks right.
A **failed stage stops the day**: it is logged as failed and does not roll forward.
Never report a result that was not observed. Never weaken a test to make it green.
Pace: work a stage, show the Check output, commit, continue; stop at each day boundary to write the PROGRESS entry.
Network-heavy jobs run as time-boxed, resumable chunks, one at a time (D21). On "@pause@" everything stops at once and
the PROGRESS entry records exactly what is saved and how to resume — a paused stage is "paused", not "failed".
**The HANDOFF section at the top of PROGRESS.md is always current.** The context can be cleared or compacted at any
moment without warning, so it is rewritten in place after every stage boundary, user decision, discovered quirk, and
before any long or background job (what is running, how to check, stop and resume it) — never only when a clear is
announced.

---

# Day 1 — Foundation

*Repo, scaffold, database. No network calls to job sources.*

### 1.1 Repository
**Do.** `git init` in Dataijob; `.gitignore` (`.env`, `.env.*` except `.env.example`, `*.db`, `.venv/`, `node_modules/`, `.next/`, `__pycache__/`). First commit = PLAN/GUARDRAILS/PROGRESS + `unvibe.md`. Ask the user to create the private GitHub repo `dataijob` and give the URL; add it as `origin`.
**Check.** `git status` clean; `git check-ignore .env` prints `.env`; `git remote -v` shows the user's URL (or the log records "remote pending — user").

### 1.2 Secrets file
**Do.** Write `.env.example` with names only: `DATABASE_URL`, `ANTHROPIC_API_KEY`, `REFRESH_HOURS=6`, `SITE_URL`, `BOT_CONTACT_URL`, `LLM_DAILY_CAP`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `CAREERJET_AFFID`, `JOOBLE_KEY`, `toapi` (ToAPIs, used only by the flyer-carousel skill for launch posts; never read by backend or web). The `toapi` value printed on 2026-12-15 must be rotated at ToAPIs; the user writes the new `.env`.
**Check.** `git ls-files | grep -c '^\.env$'` → 0; `.env.example` has no value longer than 10 chars after `=`.
**Watch.** Copying `job_search/.env` "to get started" ships the user's personal keys into a public product.

### 1.3 Backend skeleton
**Do.** `backend/` uv project, Python ≥ 3.12; deps: fastapi, uvicorn, psycopg[binary], requests, pycountry, geonamescache, anthropic, pytest. `config.py` reads env (pattern from job_search `config.py`, minus every CV/candidate field).
**Check.** `cd backend && uv run python -c "import dataijob.config"` exits 0; `grep -ri "lagos\|cv_\|micheal" backend/` → no matches.

### 1.4 Postgres in Compose
**Do.** `docker-compose.yml` with `postgres:17` (named volume, healthcheck). `DATABASE_URL` from `.env`.
**Check.** `docker compose up -d postgres` then `docker compose exec postgres pg_isready` → "accepting connections".

### 1.5 Schema v1
**Do.** `migrations/001_init.sql` + `dataijob/db.py migrate`: tables `companies` (name, ats, slug, website, regions[], status, first_fetched_at, last_ok_at, consecutive_failures), `sources`, `jobs` (id, source, external_url UNIQUE, apply_url, company_id, title, description, content_policy, location_raw, countries[], region, remote_type, salary_min, salary_max, salary_currency, salary_period, role, seniority, classified_by, posted_at, first_seen, last_seen, listed_at, missed_fetches, status active|expired|duplicate, dup_of, group_key, search tsvector), `runs`, `llm_cache`, `schema_migrations`. Indexes: `(status, listed_at DESC)`, GIN on search, trgm on company name.
**Check.** `uv run python -m dataijob.core.db migrate` twice → second run applies 0 migrations; `psql ... -c "\d jobs"` lists every column above.
**Watch.** `listed_at` nullable but ordered `DESC NULLS LAST` everywhere; Postgres puts NULLs **first** on DESC by default, which floats undated jobs to the top.

---

# Day 2 — ATS fetchers

*Port, harden and fixture-test the fetchers. Network only for capturing fixtures.*

### 2.1 Port fetchers + dates
**Do.** Copy the 7 fetchers into `sources/ats.py` returning a typed `RawJob` (dataclass: title, location_raw, url, apply_url, description_html, posted_raw, compensation_raw, source_meta). Copy `dates.py` + `test_dates.py`. New UA per D17.
**Check.** `uv run pytest tests/test_dates.py -q` passes; `grep -r "fly.dev\|personal job" backend/` → none.

### 2.2 Recorded fixtures
**Do.** Capture one real response per ATS into `tests/fixtures/ats/<ats>.json|xml` (trim to ≤ 5 jobs). Test each fetcher against its fixture via a stubbed session.
**Check.** `uv run pytest tests/test_ats.py -q` passes with one test per ATS, each asserting ≥ 1 job with non-empty title and url.
**Watch.** A hand-written fixture is more forgiving than the real API (e.g. Lever's epoch-ms `createdAt`). Fixtures are captured, never typed.

### 2.3 Descriptions for Workable and SmartRecruiters
**Do.** Find and verify a per-job detail endpoint for each (list responses carry no description — Finding 5). Implement with a per-run cap. If no endpoint verifies, set that ATS's `content_policy` to `snippet` and record it.
**Check.** For each: a captured detail fixture with description length > 200, **or** a PROGRESS line "no description endpoint verified — snippet policy" with the URL tried and its status code.

### 2.4 Teamtailor (verify or drop)
**Do.** Find Teamtailor's public job endpoint from its own docs or a customer careers site; test on ≥ 2 real customers.
**Check.** Two captured fixtures with ≥ 1 job each → add fetcher; otherwise D18 applies and the log says "dropped" with evidence.
**Watch.** A Teamtailor endpoint that needs a per-company API token is not public; don't ship a fetcher that only works with a key we don't have.

### 2.5 Compensation extraction
**Do.** Map structured salary fields only (D9): Ashby `compensation` (request `includeCompensation=true`), plus any other ATS fixture that has one. Output min/max/currency/period or all NULL.
**Check.** Test on the Ashby fixture: ≥ 1 job yields min ≤ max, a 3-letter currency, a period; a Greenhouse fixture job yields all NULL.

---

# Day 3 — Taxonomy and normalisation

*Pure functions, no network, no LLM.*

### 3.1 Taxonomy module
**Do.** `taxonomy.py`: the 10 roles of D5 and 6 seniority values of D6 as enums with display names and URL slugs. Single definition imported by API and (via generated JSON) by web.
**Check.** `uv run python -m dataijob.core.taxonomy --export > ../frontend/src/taxonomy.json`; test asserts exactly 10 roles, slugs unique.

### 3.2 Title rules
**Do.** `classify_rules.py`: title → (role | None, seniority | unknown, is_data_ai: yes/no/ambiguous). Ordered regexes; seniority from title words (Intern, Junior, Senior, Staff, Principal, Lead, Head, Director, VP).
**Check.** Unit tests on ≥ 40 real titles taken from `job_search/data/jobs.db` (query recorded in the test file header).
**Watch.** "Data Entry", "Sales Engineer – Data Platform", "AI Trainer", "Agent (customer service)" are real titles in that DB family; `job_search`'s `RELEVANT` regex matched "agent" broadly (its README admits it). Port nothing from `RELEVANT` without a test that it rejects these.

### 3.3 Location normaliser
**Do.** `normalise.location(raw) -> (countries[], region, remote_type)` using pycountry/geonamescache (D14). Regions: `remote_worldwide, us_ca, uk_eu, africa, india, apac, other`. remote_type: `remote, hybrid, onsite, unknown`.
**Check.** Tests on ≥ 60 distinct real `location` strings from the job_search DB, incl. "Remote - EMEA", "Lagos", "München", "Bengaluru", "Remote (US only)", "Hybrid | London". Unknowns return `([], None, "unknown")`.
**Watch.** "Remote (US only)" is US remote, not worldwide; classing it worldwide misleads every non-US visitor.

### 3.4 Description cleaning
**Do.** HTML → safe HTML (allowlist tags) for `full`; plain-text ≤ 300-char snippet for `snippet`.
**Check.** Test: `<script>` and `on*=` attributes stripped; snippet length ≤ 300 and ends on a word boundary.

### 3.5 Golden set (user-reviewed)
**Do.** Export 300 real titles from the job_search DB (stratified: 200 matching broad data/AI words, 100 not). Pre-fill proposed labels; **the user reviews and corrects** them in `golden_titles.csv` (columns: title, is_data_ai, role, seniority, reviewed_by).
**Check.** Every row has `reviewed_by=user`; `uv run pytest tests/test_golden.py` reports the rules-only accuracy as a number (recorded, no threshold yet).
**Watch.** Labels written by the same model that writes the classifier make D15 circular; an unreviewed golden set is the single easiest fabrication in this plan.

---

# Day 4 — LLM classifier

*First paid API calls. Needs `ANTHROPIC_API_KEY` from the user.*

### 4.1 API client
**Do.** Load the `claude-api` skill; take the current Haiku model id and request shape from it, not from memory. `classify_llm.py`: batch ≤ 25 ambiguous titles per call, JSON output validated against the taxonomy enums; per-call input-token ceiling; daily cap `LLM_DAILY_CAP`; exceptions surface, never swallowed.
**Check.** One live call on 5 golden titles returns 5 parsed labels, logged with input/output tokens.
**Watch.** An out-of-enum label ("Data/ML Engineer") silently stored corrupts filters; reject and count it.

### 4.2 Cache
**Do.** `llm_cache` keyed by normalised title (lowercase, punctuation collapsed). Rules first, cache second, LLM last.
**Check.** Classifying the same 5 titles twice → second run makes 0 API calls (asserted via a call counter).

### 4.3 Evaluate against the golden set
**Do.** Run rules+LLM over all 300 golden titles.
**Check.** Report role accuracy and is_data_ai precision; both meet D15. If not: stage fails; fix rules/prompt, never the golden labels.

*4.3 failed on 2026-12-16 (precision 88.3 %). User decision the same day: replace it with 4.3a–4.3c below. D15 unchanged.*

### 4.3a Description-aware classifier (development)
**Do.** Send Claude the title plus the first ~1,000 characters of the cleaned description (3.4) when one exists. Iterate the prompt using the **original 300-title set as a development set only**. Its labels are never edited, and its score is no longer the acceptance measure.
**Check.** Dev-set precision and role accuracy recorded per prompt version in PROGRESS, plus per-call input tokens still under the 4.1 ceiling (raised only with the measured reason).
**Watch.** Tuning on the dev set until it scores 100 % proves nothing. The only acceptance number is 4.3c's, on data the prompt never saw.

### 4.3b Golden set v2 (held out, with descriptions)
**Do.** From a live fetch of the seed registry's ATS feeds, sample about 120 titles the rules call ambiguous **and** that have a description of 300+ characters, plus about 60 rules-decided ones (precision traps included). Seed fixed; no title from the dev set. Same CSV columns plus `description_excerpt`. **The user reviews it** (no labels pre-filled on ambiguous rows). Record whether any AI tool assisted the review.
**Check.** File present with `reviewed_by=user` on every row; no overlap with `golden_titles_reviewed.csv` (normalised titles).

### 4.3c Acceptance on golden set v2
**Do.** Run rules + the 4.3a classifier over golden set v2, **once**, with the metric definitions fixed in `scripts/eval_golden.py`.
**Check.** D15: precision ≥ 95 % and role accuracy ≥ 90 %; recall reported. If it fails: stage fails, day stops, and the decision goes back to the user. Never relabel, never re-run after tuning on v2.

### 4.4 Cost estimate
**Do.** From 4.3 token counts and the share of titles the rules left ambiguous, estimate calls/day at full registry size.
**Check.** PROGRESS records the computed estimate with its inputs; `LLM_DAILY_CAP` set from it.

---

# Day 5 — Pipeline

*End-to-end on the 373 seed companies.*

### 5.1 Registry seed
**Do.** Convert `job_search/sources/job_sources.json` → `backend/data/companies.json` (373 entries minus the 5 `excluded_wrong_matches`); import to `companies`.
**Check.** `SELECT count(*) FROM companies` equals the count in the JSON, printed by both.

### 5.2 Ingest + store
**Do.** `pipeline.py`: fetch (bounded workers, default 6 — job_search OOM'd at 16 on 1 GB), normalise, classify, upsert by `external_url`; non-data/AI jobs are **not stored** (only counted per run). Streaming per source, never all jobs in memory.
**Check.** `--once` run completes; `runs` row has per-source counts; `SELECT count(*) FROM jobs WHERE status='active'` > 0 and equals the run's "stored" total.

### 5.3 Dedupe + listed_at
**Do.** Port `dupes.py` to SQL (group by company+title, merge locations). Compute `listed_at` per D7; cap `posted_at` at `first_seen` (Ashby re-publishes move dates forward — job_search `pipeline.py` comment).
**Check.** Tests: same company+title in 3 cities → 1 active row with 3 locations; a first-fetch job with no posted_at has `listed_at IS NULL`; a second-run new job without posted_at gets `listed_at = first_seen`.

### 5.4 Expiry
**Do.** D12: increment `missed_fetches` only for sources whose fetch succeeded; expire at 2.
**Check.** Test: source fetch raises → 0 jobs expired; source returns its list minus one job twice → exactly that job expired.
**Watch.** SmartRecruiters returns 200 + `totalFound: 0` for unknown companies (fixture `smartrecruiters_unknown`), so a live company that breaks looks "empty". Greenhouse, Ashby, Lever, Workable, Recruitee and Teamtailor return 404 for unknown boards (fixtures / curl, 2026-12-15) — *corrected: this plan first claimed Greenhouse returns an empty 200; that was not observed*. Personio boards vanish from DNS (ottonova, adverity). A company that had jobs and now returns empty **or** not_found is treated as a failed fetch, not "all closed".

### 5.5 Worker loop
**Do.** `worker.py`: loop every `REFRESH_HOURS`, Postgres advisory lock, write `runs` start/finish/error. Compose service `worker`.
**Check.** With `REFRESH_HOURS=0.05`, `docker compose logs worker` shows two completed runs and one "lock held, skipping" when a second worker is started manually.

---

# Day 6 — Company discovery I

### 6.1 Probe runner
**Do.** `discovery/probe.py` generalising `probe_sources.probe`: name/domain → slug variants → each ATS; resumable (`discovery_state` table), polite (per-host rate limit), records found/empty/not_found/error.
**Check.** Re-run on the 373 seed: ≥ 95 % reproduce their recorded ATS+slug (count printed); interrupted run resumes without re-probing done rows.

### 6.2 YC candidates
**Do.** Ingest yc-oss `companies/all.json` (Finding 8); derive slug candidates from name **and website domain**; filter by status/industry tags only if the field values are read from the data first.
**Check.** Candidate file row count printed; probe completes; found count printed per ATS.
**Watch.** Slug collisions: `probe_sources` already needed 5 manual "wrong matches" at 373 companies. A found board must be checked for company identity (board's company name vs candidate name, or the domain in posting URLs) before it enters the registry.

### 6.3 Identity check
**Do.** `discovery/verify.py`: accept a match only if the board's display name fuzzy-matches the candidate or the candidate's domain appears in the board's jobs; otherwise `needs_review`.
**Check.** Test with the 5 known wrong matches from `job_search` (`excluded_wrong_matches`) → all 5 rejected or `needs_review`.

### 6.4 Data/AI relevance filter for registry
**Do.** Keep a company in the registry if its board has ≥ 1 data/AI job (rules + cache) **or** it is an AI/data company by YC tags. Others go to a `watchlist` re-probed weekly.
**Check.** Registry and watchlist counts printed; `companies.json` regenerated and committed.

---

# Day 7 — Company discovery II

### 7.1 Common Crawl via columnar index
**Do.** Query the Parquet URL index for the latest crawl (Finding 7: the CDX API 504s) for hosts `boards.greenhouse.io`, `job-boards.greenhouse.io`, `jobs.lever.co`, `jobs.eu.lever.co`, `jobs.ashbyhq.com`, `apply.workable.com`, `*.recruitee.com`, `*.jobs.personio.*`; extract distinct slugs. Method (DuckDB over HTTPS, or Athena) is chosen in-stage and recorded.
**Check.** Slug file with a printed count per ATS, ≥ 1 for each of Greenhouse, Lever, Ashby. Otherwise the stage **fails** and the day stops (see Likely failures).
**Watch.** Scanning a full crawl's Parquet over HTTPS is tens of GB; filter by `url_host_name` partition columns or it runs for hours and looks hung.

### 7.2 Probe CC slugs
**Do.** Run 6.1–6.4 over CC slugs (slug is known, so one ATS call per slug).
**Check.** Found / data-AI / registry-added counts printed.

### 7.3 Curated lists
**Do.** GitHub awesome-lists of AI/data companies; each list's URL and commit hash recorded; names → probe.
**Check.** Per-list candidate and found counts printed.

### 7.4 Regional coverage report
**Do.** Script reporting active data/AI jobs per D1 region from one fresh pipeline run over the full registry.
**Check.** Report file committed with the counts and the run id. Regions with < 50 jobs are flagged for Day 8 aggregator focus (threshold chosen, not derived).

---

# Day 7R — Package refactor (inserted 2026-12-16, D22)

*Reorganise the backend into packages by responsibility. No behaviour change, no network needed except the live check.*

### 7R.1 Baseline
**Do.** Record the full test count and the public entry points that must keep working: `python -m dataijob.core.db migrate`, `python -m dataijob.pipeline --once`, `python -m dataijob.pipeline.worker`, `python -m dataijob.core.taxonomy --export`, `python -m dataijob.discovery.{probe,promote,reverify,common_crawl}`, the scripts in `backend/scripts/`, the Docker `CMD`.
**Check.** `uv run pytest -q` passes; the list is in PROGRESS with the exact counts.

### 7R.2 Move into packages
**Do.** Create `core`, `sources` (`http`, `types`, `ats/<vendor>`), `normalise`, `classify`, `pipeline` and split `discovery` per the layout table. Pure moves and splits: no logic edits. Old module paths stay as thin re-export aliases.
**Check.** `uv run pytest -q` passes with the same count as 7R.1; `python -c "import dataijob.<every old path>"` succeeds.
**Watch.** Tests that monkeypatch a module attribute (`ats.time.sleep`, `config.DATABASE_URL`, `probe.save`) silently stop patching the real code if the name now lives in another module: a green test that patches nothing. Patch where the name is used, and prove each such test still fails when its fix is reverted.

### 7R.3 Point imports at the new homes
**Do.** Update every internal import and the tests to the new paths; aliases remain only for external entry points.
**Check.** `grep` finds no internal import of an alias module; suite passes; a module-dependency check shows no import cycles (`python -X importtime` or a small script).

### 7R.4 Live and Docker check
**Do.** One real fetch per ATS through the new `sources.ats.fetch`; rebuild the worker image; run `docker compose run --rm worker python -m dataijob.core.db migrate`.
**Check.** Each ATS returns found/empty/not_found as before (counts recorded); the image builds and the command exits 0.

### 7R.5 Docs and log
**Do.** Update module docstrings that name old paths, the layout table (already the target here), and the resume commands in PROGRESS.
**Check.** `grep -rn "dataijob\.(classify_llm|classify_rules|normalise|compensation)"` in `backend/src` returns only the alias modules.

# Day 8 — Keyless aggregators

### 8.1 Terms review
**Do.** For each of the 14 job_search aggregators (+ any Africa/India candidate found), read its terms/API page and record: URL, quoted clause on commercial reuse/attribution, decision allow/deny/attribution-required.
**Check.** `backend/data/aggregator_terms.md` has one entry per source with a quote and a URL; no source enabled without `allow`.
**Watch.** "It's a public API" is not permission to republish on a competing job site; some remote boards explicitly forbid feeding other job platforms. Unclear terms = deny until the user decides.

### 8.2 Port allowed aggregators
**Do.** Port only `allow` sources into `aggregators.py` with `content_policy=snippet`, attribution text where required, and recorded fixtures.
**Check.** `pytest tests/test_aggregators.py` one test per enabled source.

### 8.3 Cross-source dedupe
**Do.** Aggregator job matching an ATS job (company+title group key) → keep ATS row, merge, mark aggregator row `duplicate`.
**Check.** Test with an aggregator fixture job copied from an ATS fixture → 1 active row, source = ATS.

### 8.4 Full run with aggregators
**Do.** Pipeline `--once` over registry + aggregators.
**Check.** `runs` row: per-source counts, 0 unhandled exceptions; duplicate count > 0 printed.

---

# Day 9 — Public API

### 9.1 Endpoints
**Do.** `GET /jobs` (filters: q, role, seniority, region, country, remote, salary_min, company; cursor pagination on `(listed_at, id)`), `GET /jobs/{id}`, `GET /facets`, `GET /meta` (last successful run finished_at, active job count), `GET /healthz`. Read-only DB role.
**Check.** Contract tests: every filter narrows results; ordering is `listed_at DESC NULLS LAST, id DESC`; expired jobs never returned by `/jobs`.

### 9.2 Performance
**Do.** Seed or use the real DB; `EXPLAIN ANALYZE` the 3 heaviest queries.
**Check.** Each uses an index (no Seq Scan on `jobs`) and runs < 100 ms locally; plans pasted into PROGRESS.

### 9.3 Expired detail pages
**Do.** `/jobs/{id}` for an expired job returns it with `status=expired` (site shows "closed") rather than 404.
**Check.** Test asserts 200 + `status: expired`.

### 9.4 API in Compose
**Do.** `api` service; CORS limited to `SITE_URL`.
**Check.** `curl localhost:8000/meta` returns JSON with a timestamp equal to the latest `runs.finished_at`.

---

# Day 10 — Website I

*Load the unvibe skill (Skill tool, `unvibe`) before any UI work, every session (D19).*

### 10.1 Next.js scaffold
**Do.** `frontend/` with the current stable Next.js (version read from `npm view next version`, pinned exactly), TypeScript, App Router. Server components fetch the API. No UI kit or template theme (they bring Inter, gradients and rounded-2xl cards with them).
**Check.** `npm run build` succeeds; `grep -ri "inter\|geist" frontend/src frontend/app` → no font imports.

### 10.2 Design brief (unvibe "before you design anything")
**Do.** Write `frontend/DESIGN.md` (a design spec, not a plan): the one-line definition of quality; who visits (job seekers scanning many listings, often on phones) and what each page must do, cut until every section has one job; the look chosen from the subject (a dense, trustworthy listings index, not a marketing landing page); the one in-text highlight idea (rule 3); fonts (≤ 2 families, none on rule 6's banned list) with a one-line reason each; cool palette (rule 7).
**Check.** `DESIGN.md` has all six items; the user approves it (logged) before 10.3.
**Watch.** The template homepage (centred hero, two buttons, "trusted by" logo row, three icon cards) is the default reflex for a job site. Dataijob's home page *is* the job list.

### 10.3 Design tokens and components
**Do.** CSS custom properties named by job (`--text`, `--text-muted`, `--bg`, `--surface`, `--line`, `--accent`, `--danger`), light and designed dark mode, the unvibe type scale in rem (body ≥ 16px, `tabular-nums` for salaries and dates), spacing scale 4…160, ~3 radii. Self-host fonts with `font-display: swap`, preload the display face. Components: job row, filter panel, pagination, empty state, "closed job" notice.
**Check.** `frontend/scripts/contrast.mjs` computes WCAG ratios for every text/background token pair in both themes and exits non-zero if any body pair < 4.5:1 or large/UI pair < 3:1; output pasted into PROGRESS. `grep -rn "#[0-9a-fA-F]\{3,6\}" frontend/src/components` → no raw hex.
**Watch.** Job metadata (remote, seniority, salary, country) invites a row of pills joined with `·` — rule 1 bans exactly that. Put it in a table-like row or running text, designed in this stage, not improvised in 10.4.

### 10.4 Job list
**Do.** Home = newest first (D7) with "Updated N min ago" from `/meta`; page revalidates every 5 minutes so each refresh appears without a deploy. Jobs new since the visitor's last visit may get the one highlight idea from 10.2 — no pulsing "NEW" dots (rule 9).
**Check.** After a pipeline run adds a job, it appears at the top within ≤ 5 min (observed, timestamps recorded).
**Watch.** Static generation at build time freezes the list; a page cached forever passes every local check and never updates in production.

### 10.5 Filters and search
**Do.** URL-driven filters (shareable, crawlable); role, seniority, region, country, remote, salary-known. Visible labels, 44×44px tap targets, focus-visible rings, an empty state that says which filter to loosen.
**Check.** Playwright test: applying each filter changes the URL and the result count matches `/jobs` for the same params; a 390px-wide run shows no horizontal scroll (`scrollWidth <= clientWidth` asserted).

---

# Day 11 — Website II and SEO

### 11.1 Job detail
**Do.** `/jobs/[id]-[slug]`: content per `content_policy` (full sanitised HTML or snippet + "Read the full posting on <source>"), salary or "Salary not stated", "Apply on company site" → `apply_url` with `rel="nofollow noopener"`. Expired → "This job has closed" + similar jobs.
**Check.** Playwright: a `full` job renders > 300 chars of description; a `snippet` job renders ≤ 300 and the source link.

### 11.2 JobPosting JSON-LD
**Do.** D11. Required fields taken from Google's current JobPosting docs (URL recorded), mapped only from real columns; `validThrough` omitted rather than invented.
**Check.** Rich Results Test (or `schema.org` validator) on 3 jobs: 0 errors; snippet jobs carry no JobPosting markup.
**Watch.** `datePosted` must be the source's `posted_at`; using `first_seen` for jobs without one tells Google a date we don't know.

### 11.3 Landing pages
**Do.** `/[role]-jobs`, `/[role]-jobs/[region|country]`, `/remote-[role]-jobs`, generated only where ≥ 1 active job exists; unique title/description per page.
**Check.** Script hits every generated route: 200, unique `<title>`, ≥ 1 job; empty combinations return 404 (not thin pages).

### 11.4 Sitemap and robots
**Do.** `sitemap.xml` (index + shards ≤ 50,000 URLs) of active jobs + landing pages; `robots.txt`.
**Check.** Sitemap URL count = active jobs + landing pages, printed by both the sitemap and a SQL count.

### 11.5 Performance and accessibility
**Do.** Lighthouse on home, list-with-filters, job detail.
**Check.** Scores recorded; Performance ≥ 90, Accessibility ≥ 95, SEO = 100 on all three (thresholds chosen).

### 11.7 Company logos (user, 2026-12-18)
**Do.** Replace the initials badge with the company's own logo where one can be found, cached so it is fetched once
and reused for every later posting by that company. Sources in order, each recorded per logo: (1) the logo the
company's own ATS board page shows (Greenhouse, Ashby, Lever, Workable … boards carry one), (2) the company website's
`apple-touch-icon` / favicon when the registry knows the domain. Store in a `company_logos` table (company id, source
URL, content type, bytes or file path, fetched_at, status), max 64 KB, re-checked monthly; served by the API from our
own host (never hot-linked, so visitors are not tracked by third parties). Initials stay the fallback.
**Check.** Count of active companies with a logo, by source, printed; 20 random logos viewed in a contact sheet and
each matched to its company (a wrong logo is worse than initials); no request from the site to a third-party host
(Playwright network log).
**Watch.** Aggregator jobs have no registry company: never guess a logo by name. A board logo can belong to a
parent or a recruiter (the wrong-company problem of 6.3): only use logos from boards whose identity is `accepted`.

### 11.6 Unvibe audit and finish
**Do.** Run the skill's audit mode in its order: (1) code search for gradients, `border-left: [3-9]px`, `<hr`/`border-bottom`, small uppercase eyebrows, `·`/`•` in markup, banned fonts, `01`–`09` in headings, `infinite` animations, missing `prefers-reduced-motion`, `transition: all`, `outline: none` without `:focus-visible`, `<img>` without size; (2) contrast for every pair (10.3 script); (3) count `--accent` uses; (4) screenshots at 390px and 1440px of home, a filtered list, a full job, a snippet job, a closed job, 404. Also: favicon, theme-color, share image, `::selection`, designed 404. Copy pass for hype words ("Unlock", "Seamless", "cutting-edge"…).
**Check.** `frontend/scripts/unvibe-grep.sh` exits 0 (each remaining hit justified in PROGRESS); contrast script exits 0; every item in the skill's finish checklist ticked in PROGRESS with evidence; user signs off on the screenshots.
**Watch.** `--accent` creeps onto every link, icon and heading; rule 11 allows it on the one action that matters (Apply) and the one highlight idea.

---

# Day 12 — Full stack and keyed aggregators

### 12.1 Compose end to end
**Do.** `docker compose up --build` from clean volumes: migrate → first run → site.
**Check.** On a clean clone: `docker compose up -d` and within one run the home page lists ≥ 1 job (observed in a browser/curl).

### 12.2 Source health
**Do.** `runs` view of per-source failures; a company with 5 consecutive failures is moved to watchlist automatically.
**Check.** Test with a stubbed failing source → watchlisted after 5 runs, not before.

### 12.3 Backups
**Do.** `pg_dump` script + restore drill.
**Check.** Restore into a fresh DB; active job count matches the source DB.

### 12.4 Keyed aggregators (gated)
**Do.** Only for keys present in `.env`: Adzuna, Careerjet (affiliate links preserved exactly as the API returns them), Jooble — each after its own 8.1-style terms entry. Missing key → source skipped with a log line.
**Check.** Per enabled source: fixture test + live run counts. Per missing key: log shows "skipped: no key".
**Watch.** Rewriting or "cleaning" a Careerjet/Jooble URL strips the affiliate tracking; the click earns nothing and nothing errors.

### 12.5 Hand-over
**Do.** README: run, configure, add a source, add a company, rotate keys.
**Check.** Following only the README on a clean clone reaches 12.1's result.

---

# Day 13 — OpenRouter first, Claude as backup (user, 2026-12-20)

Why: cut the LLM bill. The user funds OpenRouter. Free-model test 2026-12-19: Nemotron 3.5 Super was 33/36 vs Haiku's 30/36 on the jobs it answered, but free models returned 429 after 10 of 30 calls.

### 13.1 Provider chain
**Do.** `LLM_CHAIN=openrouter:<model>,anthropic:claude-haiku-5-5` in `.env`. Each batch goes to the first provider. It falls to the next on: 429 after 2 short retries (≤ 30 s in total, never the 4-minute wait), 5xx, timeout, unparseable reply, or `finish_reason=length`. Each provider has its own daily cap (`LLM_DAILY_CAP` for Claude, `OR_DAILY_CAP` for OpenRouter). The cache row and the ledger row record the model that actually answered. Chain empty or unset = Claude only, as today.
**Check.** Tests with fake clients: OpenRouter OK → 0 Claude calls; OpenRouter 429 → the same batch is answered by Claude and its ledger row names Claude; both down → titles left unlabelled and retried next run (not stored as "no"); a cap reached on one provider skips it without erroring.
**Watch.** A fallback that silently fires on every call makes it "free" on paper with the full Claude bill. Log one line per run: calls per provider.

### 13.2 Pick the OpenRouter model with the golden test
**Do.** Run `eval_golden.py --provider openrouter` on golden v2 (prompt 3, full descriptions) for 2–3 candidates: Nemotron 3.5 Super, GLM-5.3, and one cheap paid model, now that the account has credit. Every one of the 117 ambiguous jobs must be answered (no 429 gaps).
**Check.** The chosen model, on the full set: precision ≥ 90.7 % and role accuracy ≥ 87.5 % (Claude's accepted 4.3c minus 2 points), 0 unlabelled. Numbers recorded in PROGRESS with the eval file.
**Watch.** A partial run looks better than it is. Only full-set scores count.

### 13.3 Live run and cost
**Do.** One pipeline run with the chain on.
**Check.** The ledger shows calls split by provider. The Claude share is < 20 % of calls on a normal run. OpenRouter spend per day is read from the OpenRouter key endpoint and recorded.

---

# Day 14 — Full job details on our pages, direct apply links (user, 2026-12-20)

Goal: a visitor reads the whole job on Dataijob. The only link out is Apply, and it goes straight to the company's application form, with no hop through another site's page.

Today's facts (code read 2026-12-20): every listed job comes straight from a company job board (ATS), because no aggregator keys are set. Jobs with a description already show it in full. Jobs without one (3,545 after run 12) show "Read the full posting on …". For some ATSs the apply link is the posting page, not the form.

### 14.1 Fill every missing description
**Do.** Raise the backfill share so the stored jobs with no description reach ~0 within a few runs. Reuse the backfill from 11.x, with per-ATS pacing kept.
**Check.** SQL count of active jobs with no description, before and after: falls each run; < 2 % of active jobs at the end. Jobs whose board gives no text are listed by ATS in PROGRESS.

### 14.2 Direct apply links
**Do.** Per ATS, store the most direct application URL the source gives. Greenhouse: the board's own job page (`job-boards.greenhouse.io/<slug>/jobs/<id>`), not the company page that wraps it. Lever: `applyUrl`. Ashby: `applyUrl`. SmartRecruiters: `applyUrl` from the detail call. Workable: `application_url`. Fall back to the posting URL only when there is none.
**Check.** A script follows the stored apply link for 10 jobs per ATS and records the final URL. ≥ 90 % end on the ATS's own application page with 0 extra redirects. The results table goes in PROGRESS.
**Watch.** Never rewrite links from a source whose terms require its own link (Adzuna, Careerjet and Jooble affiliate links, 12.4). Those stay exactly as given.

### 14.3 Job page shows everything
**Do.** The job page shows the full description, pay, location, level, company and logo. "Read the full posting on …" appears only when there is truly no text. Links inside a description open the company's own pages directly.
**Check.** Playwright: a full job shows its description and exactly one outbound Apply link; a job without text shows the fallback line. Count on the live data: share of active jobs whose page has a full description (target ≥ 98 %).

---

# Day 15 — Option A: one small server (user, 2026-12-20)

About $5 a month, flat price. Everything from 12.1 runs on one machine with Docker Compose.

### 15.1 Server (user buys it)
**Do.** The user buys one Linux server (Ubuntu LTS, ≥ 4 GB RAM, ≥ 40 GB disk; the provider and price are checked at buying time) and sends its IP address. I add an SSH key login and turn off password login. Firewall: only 22, 80 and 443 open. Postgres stays inside Docker, not on a public port.
**Check.** From outside, `nc -z <ip> 5432` fails; ssh with the key works and with a password is refused.

### 15.2 Deploy
**Do.** Clone the repo, write the server's `.env` on the server only (keys typed there, never committed), `docker compose up -d`, and load the database from a fresh `backup.sh` dump. Add Caddy in front for HTTPS once the domain points at the server.
**Check.** `curl https://<domain>/` returns 200. Job count = local count at the time of the dump. The worker's first run on the server finishes with 0 errors.

### 15.3 Go public
**Do.** Set `SITE_URL=https://<domain>` and remove `NOINDEX`. Submit the sitemap. Run Google's Rich Results Test and PageSpeed (the 11.2 and 11.5 leftovers).
**Check.** robots.txt allows crawling; the sitemap lists real URLs; the Rich Results Test is valid on 3 job pages; the PageSpeed score is recorded.

### 15.4 Keep it alive
**Do.** A nightly `backup.sh` cron, keeping 7 days, plus a weekly copy off the server. Docker restart policies. Log rotation. A one-line health check (`/healthz` and the age of the last run) in the README.
**Check.** A restore drill on the server from last night's dump matches the counts. Rebooting the server brings the site back by itself.

## Verification

1. `cd backend && uv run pytest -q` — all tests.
2. `uv run python -m dataijob.core.db migrate` — idempotent.
3. **`docker compose run --rm worker python -m dataijob.pipeline --once` then compare `runs` counts with `SELECT count(*) FROM jobs WHERE status='active'`** — the one that matters most: it proves the site shows what the sources returned, no more, no less.
4. `uv run pytest tests/test_golden.py` — classifier against user-reviewed labels.
5. `cd web && npm run build && npx playwright test`.
6. `curl localhost:8000/meta` — freshness.

## Where a stage is most likely to fail

| Stage | Risk |
|---|---|
| 7.1 Common Crawl | CDX already 504s; Parquet scans are huge. If it fails, the 3,000 aim (D16) likely isn't met; the plan continues on YC + lists after a logged failure day. |
| 4.3 Classifier eval | D15 is strict on a messy title space; may need several rule/prompt iterations. Labels must not move. |
| 6.2/6.3 Discovery matching | Slug collisions at 10× scale; wrong companies on the site are worse than missing ones. |
| 5.4 Expiry | Empty-200 responses can mass-expire a company; only fixtures with real empty responses prove the guard. |
| 8.1 Terms review | Several aggregators may forbid reuse, shrinking Africa/India coverage, which the ATS feeds already serve poorly. |

## Risks carried knowingly

- **No independent test of the classifier.** Golden set v2 was labelled by Claude (its row 1 note), so 4.3 has no independent acceptance result; on it, prompt v3 missed 11 of 84 data/AI jobs and gave a wrong role for ~1 in 8. Accepted by the user on 2026-12-16 to keep moving.

- Workday employers (large enterprises, banks) are not covered. Their jobs are absent, not misrepresented.
- Africa/India/APAC coverage will be thinner than US/EU at launch; Day 7.4 measures it rather than hides it.
- Salary is missing for most jobs (D9). Shown as "Salary not stated".
- Location parsing will leave some jobs "Location not specified".
- yc-oss is community-maintained; it may lag or change shape.

## Out of scope

Monetisation (affiliate optimisation, paid listings, employer posting), email alerts, user accounts, hosting and
deployment, analytics, admin dashboard, Workday, LinkedIn/Indeed/Glassdoor data, mobile apps, multilingual UI.

Launch promotion (social posts) is out of scope for the build. When it starts, use the **flyer-carousel** skill
(it uses the `toapi` key in `.env`); the carousels use the palette and fonts from `frontend/DESIGN.md` so the posts and
the site read as one brand, and every job count on a slide comes from a SQL query, not a round number.
