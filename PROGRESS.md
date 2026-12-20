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

## HANDOFF — read this first (written 2026-12-17 before the user cleared the context)

### Where the build is
| Day | State |
|---|---|
| 1–3, 5, 6, 7R | complete |
| 4 | complete; 4.3c closed 2026-12-17 (precision 92.7 %, recall 90.5 %, role 89.5 %; Claude-labelled test set) |
| 7 | 7.1 passed (Lever caveat); 7.3 complete (116 list errors to retry); **7.2: 1,274 Workable slugs left**; **7.4 not done** (needs the full run) |
| 8 | 8.1–8.3 passed; **8.4 pending** — the same full run as 7.4 |
| 9 | 9.1–9.4 passed (API in Compose) |
| 10 | 10.1, 10.2, 10.3, 10.5 passed; **10.4 live check pending** (user: do it on the next on-power day) |
| 11 | 11.1, 11.3, 11.4, 11.6 (user approved) passed; 11.2 passed locally (Rich Results Test needs a domain); 11.5 partial (perf 70–87 at CPU×4, 99–100 calibrated; a11y + SEO 100); 11.7 built, full logo fetch pending |
| 12 | 12.1 passed on a 15-company clean install; 12.2, 12.3, 12.5 passed; 12.4 gate passed, no keyed source built (no keys) |
| **Next (on power, one batch)** | `docker compose up -d --build` (worker 30-min refresh + frontend container) → observe 10.4 (a new job at the top within 5 min); Workable remainder `probe --source cc` + `probe --source lists` (116 retries), reverify, promote; full run → `scripts/region_report.py` (7.4) + 8.4 check; `python -m dataijob.discovery.logos --keep-awake`. Then: domain + hosting (user), Rich Results Test, PageSpeed on the real host |

### State on 2026-12-18 (SQL on the dev DB, after run 10)
- jobs: **1,841 active** (1,632 company ATS `full`, 209 aggregator `snippet`), 345 duplicate, 0 expired.
- companies: **2,725 active**, 8,287 watchlist; **2,426 active companies never fetched** (the next full run is their
  first fetch → undated jobs get `listed_at` NULL by design, D7).
- company_logos: 25 ok of 45 checked (sample only; full fetch pending).
- runs: last id 10 (run 10 = aggregators-only, 98 new jobs). Migrations up to `008_source_health.sql`. `.env` REFRESH_HOURS=0.5.
- Docker (dev project `dataijob`): `postgres` + `api` running; **`worker` STOPPED** (starts with the on-power batch);
  `frontend` service defined, not started (a local `npm run start` serves :3000 when needed). The e2e test project
  `dataijob-e2e` was removed with its volume.
- LLM: claude-haiku-5-5, cap 3,500/day; a clean install has an empty cache (its first full run costs ≈ $1–2).

### Fly.io trial LIVE (2026-12-18 19:55 UTC): https://dataijob.fly.dev — take down when the user says
- Resumed with option A: 8 × 4 MB parts uploaded in 5 min (no retries), md5 a89b3a4b0581e51c3b86cc6d156b58d6 matched,
  `pg_restore` on the machine 19:53:53 → 19:54:36, exit 0. Fly DB: 12,030 active jobs, 12,290 companies, 1,366 logos.
- Checked from outside: `/` 200 ("12,030 open roles", 20 cards), `/data-engineer-jobs`, `/roles`, `/companies`, a job
  page, a logo (image/png) all 200; robots.txt `Disallow: /`; pages carry `noindex, nofollow`.
- The Fly copy is a snapshot (no worker on Fly). Local stack: postgres, api, frontend up; **local worker stopped** since
  the pause (`docker compose start worker` to resume). Temp password copy and upload parts deleted.

### Fly.io one-day trial (2026-12-18, user: "just for today … bring it down asap") — TAKE DOWN WHEN THE USER SAYS
- Apps (org `personal`, region lhr): `dataijob` (website, 512 MB, sleeps when idle, NOINDEX=1),
  `dataijob-api` (API only, 256 MB, sleeps when idle), `dataijob-db` (postgres:17 image, 256 MB, 1 GB volume `pgdata`,
  private network only). No worker on Fly: the Fly copy is a snapshot; refreshes keep running locally.
- Managed Postgres was not used: flyctl v0.5.10 offers only Basic ($38/mo) and up; the docs' $4 Developer plan was
  rejected (`unknown plan "dev-256"`).
- Secrets: `dataijob-db` POSTGRES_PASSWORD, `dataijob-api` DATABASE_URL (→ dataijob-db.internal). Password copy in the
  session scratchpad only, deleted after the restore.
- **Take down (stops all charges):** `fly apps destroy dataijob -y; fly apps destroy dataijob-api -y;
  fly apps destroy dataijob-db -y` (destroying dataijob-db also deletes its volume). Check: `fly apps list`.

### Exact commands (run from `backend/`, Git Bash; quote paths — "My files" has a space)
- Tests: `uv run pytest -q` → expect **329 passed, 1 skipped** (~45 s). Pipeline tests use the separate DB `dataijob_test`.
- Lint for undefined names: `uvx ruff check --select F src scripts tests`
- List chunk (7.3): `uv run python -m dataijob.discovery.probe --source lists --keep-awake --max-minutes 20 --workers 24`
- Common Crawl remainder (7.2): `uv run python -m dataijob.discovery.probe --source cc --keep-awake --max-minutes 20`
- YC remainder (6.2): `uv run python -m dataijob.discovery.probe --source yc --keep-awake --max-minutes 20`
- After any probe chunk: `uv run python -m dataijob.discovery.reverify` then `uv run python -m dataijob.discovery.promote`
- Full run (7.4 + 8.4), through the worker lock so it can't double-run:
  `uv run python -c "from dataijob.discovery.pacing import keep_awake; keep_awake(); from dataijob.pipeline.worker import run_locked; run_locked('manual')"`
  then 7.4's region report (SQL on `jobs.regions` of active jobs; flag regions < 50 jobs) — not written yet.
- Aggregators only (quick live check): `uv run python -m dataijob.pipeline --once --aggregators-only`
- Migrations: `uv run python -m dataijob.core.db migrate`. Taxonomy JSON for the frontend: `uv run python -m dataijob.core.taxonomy --export > ../frontend/src/taxonomy.json`

### How to work with this user (standing instructions)
- **"@pause@" / "pause"** → stop every process I started at once, fix half-written state, log, commit, start nothing.
- Laptop on weak battery: long network work runs in **20-minute chunks**, one network-heavy job at a time, with keep-awake.
- **Always check for silent failures**: the probe has a watchdog (stops on 3 min without saves or > 30 % errors in the
  last 40); check early health ~3 min into any long job; never wait for a chunk that may have failed silently.
- Explain in plain language; tables are welcome. Ask before outward-facing actions. Pushing to GitHub is approved
  (the user said "save it in the github"); the repo is PUBLIC by the user's choice ("forget about the public repo issue").
- Website work: load the **unvibe** skill first (D19). Promotion carousels: **flyer-carousel** skill (uses `toapi` in `.env`).

### This machine and network (learned the hard way)
- Windows 11, Git Bash + PowerShell. Python 3.12, uv 0.9.25, Node 24, Docker Desktop (must be running), `gh` NOT installed.
- DB: Docker Postgres 17 on **127.0.0.1:5433** (5432 is a local PostgreSQL install). Use 127.0.0.1, not localhost (2.1 s
  vs 0.03 s per connect). `.env` holds DATABASE_URL, POSTGRES_PASSWORD, ANTHROPIC_API_KEY, LLM_DAILY_CAP=3500,
  REFRESH_HOURS=6, `toapi` — **never print `.env` values**.
- Network is slow (1–1.5 s per request) and **DNS is flaky**: Windows `getaddrinfo` [Errno 11002] = temporary; fixed by
  `sources/http.get_resolving` retries. Personio once gave false "not found" from this (ottonova is live).
- Docker Desktop's VM DNS sometimes fails image builds ("lookup registry-1.docker.io: no such host") → just retry.
- The PC **sleeps** when idle on battery → long runs must use `--keep-awake` (released when the process ends).
- Each new TLS connection used to reload the CA bundle (~1.7 s CPU) → one shared SSL context in `sources/http.py`.
- Host behaviour: Workable 429s with `Retry-After: 0` → 1 request at a time, ≥ 4 s apart, excluded from name-guess probing;
  Teamtailor/Recruitee drop connections under bursts → 1 at a time, 0.5 s, ≤ 2 slug guesses; Personio 2 at a time;
  Himalayas caps `limit` at 20 per page; `jobs.lever.co` is absent from Common Crawl (3 crawls checked);
  Common Crawl CDX API returns 504 → the Parquet index via DuckDB works.

### Code map (backend/src/dataijob, D22)
`core/` config, db, dates, taxonomy · `sources/` http (session, retries), types (RawJob, FetchResult), `ats/<vendor>.py`
×8 + detail, `aggregators/` himalayas, remoteok · `normalise/` location, description, salary · `classify/` rules,
prompts (v1–v3; **v3 active**, PROMPT_VERSION in the cache key), ledger, llm (`claude-haiku-5-5`) · `pipeline/` types,
collect (+ aggregators), label, store (company board beats aggregator copy), expire, run, worker · `discovery/` pacing,
candidates, probe (watchdog, `--max-minutes`), verify, reverify, promote, common_crawl, lists. Old module paths
(`dataijob.config`, `.worker`, `.classify_llm` …) are aliases that ARE the new modules.

### Data files (backend/data)
`companies.json` (regenerated by `promote` from the table — never by `scripts/seed_registry.py`, which rewrites it with
the 371 seed) · `golden_titles_reviewed.csv` (user-reviewed, dev set) · `golden_v2.csv` (labelled by Claude per its row 1
note) · `eval_*.json` · `cc_slugs_CC-MAIN-2026-47.json` · `discovery_review.json` (252 boards for a human look) ·
`aggregator_terms.md` (quotes + decisions) · `GOLDEN_REVIEW.md`, `GOLDEN_V2_REVIEW.md`.

### Open items for the user
- **Remotive**: terms say "do not submit Remotive jobs to third Party websites" → disabled; recommended: leave off or ask them.
- 252 boards in `discovery_review.json` (optional review). Rotate the `toapi` key (exposed on 2026-12-15). Adzuna /
  Careerjet / Jooble keys for 12.4 (optional).

### Known gaps / things that will bite later
- Common Crawl boards on Ashby/Lever/Personio are **named by slug** (e.g. "openai") — fix display names before Day 10.
- Website obligations (Day 10–11): aggregator jobs show "via Himalayas" / "via Remote OK" + link; Remote OK links WITHOUT
  nofollow (`sources.link_follow`); no JobPosting markup on snippet jobs; no Remote OK logo.
- The full run will send the new companies' unclear titles to Claude: estimate ~$1–2; cap 3,500 calls/day.
- Classifier has no independent acceptance test (PLAN "Risks carried knowingly").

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

## Day 2 — ATS fetchers — 2026-12-15 — all 5 stages passed

Guardrail 4.12: `job_search` HEAD `aac0fc6`, 0 changed files — before Day 2 and after (re-checked at end of day).

**2.1 Port fetchers + dates — passed.** `dates.py` copied byte-identical (`cmp` → identical), `test_dates.py` with only the
import line changed → `18 passed`. `sources/ats.py` rewritten around a `RawJob` dataclass; every field mapping read from
captured responses (below), not from memory. `FetchError` (timeouts, 429/5xx after 3 tries, bad bodies) is separate from
`not_found` (D12). `grep -rn "fly.dev\|personal job" backend --include=*.py` → none.
Decided: `country_hints` + `remote_hint` added to RawJob — Lever (`country: "SG"`), Workable (`countryCode`), Recruitee
(`country_code`), SmartRecruiters (`country: "in"`), Ashby (`addressCountry`), Teamtailor (`<country>`) send structured
values; 3.3 should prefer them over parsing text.
Decided: Ashby `workplaceType` beats `isRemote` (OpenAI job 0 has `isRemote: true`, `workplaceType: "Hybrid"`).

**2.2 Recorded fixtures — passed.** `scripts/capture_ats_fixtures.py` (live, UA `Dataijob-bot/0.1`). Board sizes at capture:
greenhouse/databricks 791, ashby/openai 907, lever/palantir 310, workable/huggingface 7, recruitee/bunq 21,
personio/prewave 8, smartrecruiters/Nexthink 62. Unknown slug `dataijob-no-such-company-x7`: Greenhouse **404**, Ashby 404,
SmartRecruiters **200 + totalFound 0**; by curl also Lever 404, Workable 404, Recruitee 404.
Found: Personio `ottonova` and `adverity` (active in the Oct registry) no longer resolve on .com or .de; `prewave` answers on
.de, `ada` on .com. Lever `spotify` (active in Oct) returned 0 jobs. → the 373-company seed is partly stale; 6.1 re-probes it.
Incident: a second capture run overwrote `recruitee.json` with newer live data; restored from git; capture script now
refuses to overwrite without `--force`. `.gitattributes` marks fixtures `-text` (no CRLF conversion).
`uv run pytest tests/test_ats.py` → 17 passed (one test per ATS + mapping asserts + unknown-board + 503→FetchError).

**2.3 Descriptions for Workable and SmartRecruiters — passed (both verified, `full` policy kept).**
Workable: `apply.workable.com/api/v2/accounts/{slug}/jobs/{shortcode}` → 200, `description` 5,183 chars (v1 identical keys;
`/widget/.../jobs/{sc}` → 404). Not in Workable's public docs — it is what its careers pages call.
SmartRecruiters: the list item's `ref` (`api.smartrecruiters.com/v1/companies/{c}/postings/{id}`) → `jobAd.sections`
(4 sections, 877–3,157 chars), plus `postingUrl`/`applyUrl`. `jobs.smartrecruiters.com/{c}/{id}` → 200 (first try timed out, retry 200).
`fetch_detail` + `DETAIL_CAP_PER_RUN = 300` (chosen); pipeline calls it only for new data/AI jobs. Tests → 20 passed.

**2.4 Teamtailor — passed, included (D18).** Web search pointed at `{slug}.teamtailor.com/jobs.rss`. Verified live:
tibber 10 items, backtick 2, career 14; unknown slug → 404. `?page=2` and `?per_page=100` are ignored (same items);
career feed 14 = 14 distinct job links on its /jobs page, so not capped at 10. Fixtures `teamtailor.xml` (career),
`teamtailor_tibber.xml` (custom domain jobs.tibber.com). Tests → 41 passed.
Unverified: whether very large Teamtailor boards (> ~100 jobs) are complete in the feed.

**2.5 Compensation — passed.** Live scan (not saved): Ashby 6 boards → Salary components 1,223, intervals `1 YEAR` and
`1 HOUR` only, 13 currencies; Equity listed before Salary in 4/5 OpenAI fixture jobs. Recruitee ubimet 8/9 jobs with
`period: "month"`, amounts as strings; bunq 0/21. Lever provectus 3/32 with `salaryRange` (`per-year-salary`); palantir 0/310.
Fixtures `recruitee_salary.json`, `lever_salary.json`. `compensation.parse` maps only those observed values; unknown
interval, several Salary components, min > max, or bad currency → None. `uv run pytest -q` → **47 passed**.
Unverified: Recruitee periods other than `month`, Lever intervals other than `per-year-salary` (they return None until seen).

Corrected in PLAN: 5.4 Watch claimed Greenhouse returns an empty 200 for removed boards — not observed; it returns 404.

## Day 3 — Taxonomy and normalisation — 2026-12-15 — 3.1–3.4 passed, 3.5 waiting on user

job_search: HEAD `aac0fc6`, 0 changed files at end of day. All job_search reads were `?mode=ro`.

**3.1 Taxonomy — passed.** `taxonomy.py`: 10 roles (D5), 6 seniority keys (D6 incl. `unknown`), 7 region keys.
`python -m dataijob.taxonomy --export > web/src/taxonomy.json` → `{'roles': 10, 'seniority': 6, 'regions': 7}`;
`tests/test_taxonomy.py` → 3 passed (counts, unique URL-safe slugs, role/region slugs don't collide).
Decided: slugs (`ai-engineer`, `mlops-engineer`, …) — they become public URLs.

**3.2 Title rules — passed.** Survey: 28,878 distinct titles in job_search; "agent" 390, "analyst" 800,
head/director/VP 1,658, annotation/trainer/rater 129. `classify_rules.py` precision-first; job_search `RELEVANT` and
`EXCLUDE_TITLE` not ported (reasons in module docstring).
Sampling rule output found real false positives ("AI Sales Engineer, EMEA", "Director, Enterprise Sales (AI & Digital
Natives)", "Director, AI-Enabled Fraud Prevention…", "Solutions Architect, AI/Cloudflare Developer Platform") → rules
tightened; all kept as regression tests. A failing test caught "Data Annotation Specialist, Data Science" labelled
data_scientist → split ALWAYS_OUT from context exclusions (code was wrong, not the test).
Integrity incident: I had shortened one real title in a test ("Head of Sales Data Science & Analytics"); restored the
verbatim "Senior Manager, Head of Sales Data Science & Analytics " and added a check: 66/66 test titles exist verbatim
in the DB. Final distribution over 28,878 titles: yes 1,625, ambiguous 2,884 (10.0 %), no 24,369.
Seniority bug found while building 3.5: "Product Manager" counted as lead_plus via "manager" → fixed, 2 real-title tests.

**3.3 Location normaliser — passed.** 6,880 distinct location strings surveyed. Libraries inspected, not assumed:
geonamescache 34,006 cities (min pop 0 → filtered to ≥ 15,000), continent codes, 51 US states; pycountry 13 CA
subdivisions; pycountry lookup fails for "UK", "Turkey", "Russia", "Ivory Coast", "Perú", "Deutschland" → small alias
table limited to spellings seen in data + geonames country names.
Decided (logged in module): city→country only if top population ≥ 10× the next (Cambridge UK 145,674 / CA 129,920 / US
110,402 → unknown); bare "Remote" = no region (only worldwide/anywhere/global → remote_worldwide); Western Asia (UN M49,
18 codes) → `other`, not APAC.
**Schema change:** `migrations/002_regions_array.sql` — `region text` → `regions text[]` + GIN (a job can be in several
regions). migrate → applied 1, then 0.
Review of 90 real outputs found 5 bugs (UK as 2-letter code, "Remote- Canada", "+ 3 more", "Office", word-strip) → fixed.
Over all 6,880 strings (before fixes): 969 without a country, 853 without a region; run time 0.9 s after a 2.1 s index build.
`tests/test_normalise_location.py`: 66 distinct verbatim strings (verbatim check passes) → 187 passed in total.

**3.4 Description cleaning — passed.** `nh3` 0.3.8 (API read via `help(nh3.clean)`), allow-list p/br/ul/ol/li/strong/b/
em/i/h2–h4/a/blockquote, `href` only, http/https/mailto, `rel="nofollow noopener noreferrer"`; script/style/iframe/svg…
dropped with content. Snippet ≤ 300 chars, word boundary, "…". Tested on every captured fixture description across
8 ATS (≥ 25 descriptions) + hostile HTML → 251 passed.

**3.5 Golden set — passed after user review (see addendum).** `scripts/build_golden_set.py` (seed 20261215, test titles excluded):
300 rows = 80 rules-yes (8 per role), 120 ambiguous (**is_data_ai/role left empty on purpose** — these are the LLM's
cases; pre-filling them would make 4.3 circular), 60 rules-no with data/AI words, 40 rules-no plain.
Deviation from PLAN wording ("200 matching data/AI words, 100 not"): 260 rows carry data/AI words; decided because the
precision traps are the informative "no" rows.
`tests/test_golden.py` → shape passes; label checks and rules-only report **skip** ("300 of 300 rows lack reviewed_by=user").
Suite: 254 passed, 2 skipped.

**3.5 addendum — user review received 2026-12-15.** The user saved it as `backend/data/golden_titles_reviewed.csv`
(original `golden_titles.csv` deleted by the user); `tests/test_golden.py` now points at that name.
Checked, not assumed: UTF-8 with BOM, comma-delimited, 300 rows, same ids; `title` and `rules_*` columns byte-equal to the
generated file (`git show HEAD:` comparison); reviewed_by = user on 300/300; 120/120 ambiguous rows filled; all role and
seniority values valid keys. Labels: yes 123, no 177. User changed 6 of 180 pre-filled rows (e.g. "Research Scientist,
Life Sciences" yes→no; "Manager, Analytics, Fraud, UK" no→yes/data_ai_leadership) and 2 seniority values; 60 rows have notes.
`pytest tests/test_golden.py -s` → 3 passed; **rules-only on the 180 decided rows: is_data_ai precision 96.2 %, role
accuracy 97.4 %, seniority accuracy 99.3 %**; 120 ambiguous rows left for the LLM.
Open question to the user: whether an AI tool drafted the labels/notes (the notes are uniform in style). If it was
Claude, 4.3 would measure Claude against Claude; recorded so 4.3's result is read accordingly.
Not done on purpose: rules were not re-tuned against the golden labels (that would overfit the measure; GUARDRAILS 1.4).

## Day 4 — LLM classifier — 2026-12-16 — 4.1, 4.2 passed; **4.3 FAILED**; day stopped

Golden-set provenance question (did an AI tool draft the labels?) — asked 2026-12-15, **unanswered**; 4.3 is read with that open.

**4.1 API client — passed.** claude-api skill loaded; model `claude-haiku-5-5` ($0.10/$0.50 per 1M), `output_config`
`{"effort": "low", "format": json_schema}` with `role` as an enum of the 10 taxonomy keys + "none"; SDK retries; typed
errors. Only is_data_ai + role asked (seniority stays with rules). Per-call input ceiling 4,000 tokens; ledger table
`llm_usage` (migration 003); **no cap configured → the code refuses to call** (CapReached), tests pass explicit caps.
Live: 5 ambiguous golden titles, one call → 5 labels, all 5 equal to the user's labels; usage 1,073 in / 363 out, 0 rejected.

**4.2 Cache — passed.** Same 5 titles again with a client that raises if called → `labels: 5 | sources: ['cache'] | API calls: 0`.
Incident (fixed): fake-client tests wrote 2 fake calls into the real ledger (ledger read 3 calls with 1 real). Fix: tests
use model `test-fake-model`, deleted in teardown; new test asserts the real model's ledger is unchanged; today's real row
restored to the observed 4.1 values (1 call, 1,073/363, 5 titles). After the full suite: real ledger 1 call, cache 5 rows.
Incident (fixed): suite took 112 s — `localhost` connect 2.10 s vs `127.0.0.1` 0.03 s (measured; IPv6 tried first on
Windows). `.env` DATABASE_URL host changed to 127.0.0.1 (value not printed); `.env.example` note. Suite: 262 passed in 23.6 s.

**4.3 Evaluate against the golden set — FAILED.** Definitions fixed in `scripts/eval_golden.py` before the run
(precision = TP/(TP+FP); role accuracy = same role / TP; recall reported, no threshold; unlabelled = predicted no).
`uv run python scripts/eval_golden.py --cap 8` → 180 rules, 5 cache, 115 LLM; 0 unlabelled.
**precision 88.3 % (TP 106, FP 14) — below D15's 95 %; role accuracy 91.5 % (passes 90 %); recall 86.2 % (FN 17).**
Full error list in `backend/data/eval_4_3.json`. Of 40 errors, 34 are LLM, 6 rules (3 FP research-scientist/leadership,
1 FN "Manager, Analytics, Fraud, UK", 2 wrong role).
On the 120 ambiguous titles Claude agrees with the user on 93 (77.5 %); errors go both ways and cluster on generic
"Software Engineer, Agent …" / "… AI …" titles where the user's own calls differ by subtle wording.
Offline comparison from cached labels (no API cost): rules only, ambiguous not listed → precision 96.2 %, role 97.4 %,
**recall 62.6 %** (passes D15, loses ~37 % of the user's data/AI jobs).
Found: only 57/300 golden titles (28/120 ambiguous) have a stored description in job_search — the current golden set
cannot measure a title+description classifier, which is what the live pipeline would run.
Ledger after 4.3: 6 calls, 8,478 input / 7,070 output tokens (≈ $0.0044 at the skill's listed prices), 120 titles, 0 rejected.
Not done on purpose: no prompt or rule re-tuning against these labels (that would make the 300 a training set, not a test);
no change to D15.

**Decision after the 4.3 failure (user, 2026-12-16, via question):** "New test with descriptions". Options offered:
new held-out test with descriptions (chosen); launch rules-only (96.2 % / recall 62.6 %); split current set; lower the
95 % bar. PLAN gains 4.3a (description-aware classifier, original 300 = dev set only), 4.3b (golden set v2: ~120
ambiguous + ~60 rules-decided live titles with descriptions, user-reviewed, no overlap), 4.3c (single acceptance run
on v2 against unchanged D15). The original set's role changes from test to development data — recorded so its later
scores are not mistaken for acceptance results.

**4.3a Description-aware classifier — passed (development stage; its numbers are not acceptance results).**
Code: `classify_jobs(title, description)`; excerpt = cleaned description ≤ 1,000 chars (3.4 `snippet`); cache key =
`p<prompt version>|<normalised title>|<sha1(excerpt)[:12] or ->` so a new prompt or different job text never reuses an
old answer; the 120 existing v1 rows re-keyed to `p1|…|-` (UPDATE 120). Re-running v1 from cache reproduced 4.3 exactly
(precision 88.3 %, role 91.5 %, recall 86.2 %; 0 new calls) — refactor faithful.
Bugs found and fixed: (1) a call over the token ceiling raised **before** it was ledgered — a billed call went unrecorded;
now ledgered first (test added); the missed call added by hand (calls +1, input +4,417; its output tokens are unknown).
(2) cap counted all models; now per model. Ceiling breaches: 9,000 chars + v2 → 4,417 tokens; 7,000 chars + v3 → 4,114;
`BATCH_CHARS` lowered to 6,000 (ceiling unchanged at 4,000).
Rules changed from dev-set findings: plain "Research Scientist" needs an AI/ML signal; a function word (finance, sales…)
between "Head of" and "AI" is not data leadership; "model evaluation|evals" added as AI-research signal. One test
expectation changed deliberately ("Member of Technical Staff, Integration/RL Team (Research Engineer)" ambiguous →
research_scientist); 3 dev titles added as tests. Suite: 269 passed.
Dev results, original 300 with job_search descriptions where present (57/300; 28/120 ambiguous):
| prompt | precision | role acc. | recall | notes |
|---|---|---|---|---|
| v1 titles only | 88.3 % | 91.5 % | 86.2 % | the failed 4.3 run |
| v2 title+desc, "borderline → false" | 92.5 % | 91.8 % | 79.7 % | `eval_dev_v2.json` |
| v3 title+desc, builders of AI count | 87.7 % | 93.0 % | 92.7 % | `eval_dev_v3.json` |
On ambiguous titles only (cached, offline): with description (n=28, 11 positives) v2 100 % precision / 36.4 % recall,
v3 69.2 % / 81.8 %; title-only (n=92) v2 77.3 % / 50.0 %, v3 70.7 % / 85.3 %. Samples too small to separate them
reliably. Remaining errors are near-identical titles the user labelled differently (e.g. "Forward Deployed Engineer -
Tokyo" no vs "Senior Forward Deployed Engineer (AI Agent)" yes) — further prompt tuning would fit the dev set itself.
Spend today: ledger 20 calls, 59,397 input / 19,878 output tokens (≈ $0.016 at the skill's listed prices) + the
4,417-token call's unknown output.

**Prompt frozen (user, 2026-12-16):** v2 "strict" chosen for 4.3c over v3; `PROMPT_VERSION = 2`.

**4.3b Golden set v2 — built, waiting on user review.** `scripts/build_golden_v2.py` (seed 20261216): live fetch of
the 284 active seed companies on ATS with list descriptions → 284/284 fetched, 0 failed, 14,330 candidate titles (dev
titles excluded, description ≥ 300 chars). Sample: 120 rules-ambiguous + 30 rules-yes + 30 rules-no-with-signal = 180
rows from 98 companies. Verified: 0 overlap with dev, 0 duplicate titles, ≤ 3 per company, excerpts 978–999 chars,
180/180 labels empty (no pre-fill at all this time). Guide: `backend/data/GOLDEN_V2_REVIEW.md` (asks the user to name any
AI tool that assists). Tests: v2 shape/no-overlap passes; label validity skips until reviewed. Suite passes.
Known limitation, recorded before the test: excerpts are the first ~1,000 characters and often begin with company
boilerplate ("About Anthropic …"), so the classifier may see little of the role itself. Not changed after the freeze.

**4.3b — labels received 2026-12-16.** 180/180 labelled; `reviewed_by` = "myself" (not "user"); row 1 note:
"LABELED BY CLAUDE (Anthropic), not by user. Claude-vs-Claude: dev check only, not the independent final test."
Fixed columns byte-equal to the generated file (`git show HEAD:` comparison); labels yes 84 / no 96; 50 rows with notes.
Committed as received.

**User decision (2026-12-16):** "please just lets move ahead with this. recall is more important to me than precision."
→ D15 replaced by D15b (recall ≥ 90 %, role accuracy ≥ 90 %, precision floor ≥ 80 %; thresholds chosen by Claude
before the run). Because the v2 labels are Claude-made, the run below is a development check, not acceptance, so both
prompts were measured on it.

**4.3c — NOT PASSED; moved past at the user's request.**
`eval_golden.py --golden data/golden_v2.csv --descriptions csv` (180 rows, 120 sent to the LLM per prompt):
| prompt | precision | role acc. | recall | TP / FP / FN |
|---|---|---|---|---|
| v2 strict | 98.2 % | 88.9 % | 64.3 % | 54 / 1 / 30 |
| v3 inclusive | 90.1 % | 87.7 % | 86.9 % | 73 / 8 / 11 |
Neither meets D15b (v3 misses recall by 3.1 points and role accuracy by 2.3). Prompt switched to **v3** (best recall);
no further tuning (user asked to proceed). Risk recorded in PLAN "Risks carried knowingly": no independent classifier
test exists. Results: `backend/data/eval_v2set_prompt2.json`, `eval_v2set_prompt3.json`.

**4.3c — reopened and closed 2026-12-17 (user: "starting from 4.3c … we must finish whatever issue there first …
just do what is reasonably okay").** The user will not label a test set; the Claude-labelled v2 stays the only test.
Fix chosen from the limitation recorded in 4.3b *before* any test (not from the v2 errors): the excerpt was the first
1,000 characters. Measured on the full live texts: the first role heading sits at median character 999 (p25 544,
p75 1,626; 167/178 ads have one) — half the old excerpts never reached the job itself.
- `scripts/fetch_golden_v2_full.py` → full text for 178/180 rows (175 by URL, 3 by title; 2 postings gone keep the
  CSV excerpt) in `data/golden_v2_full.json`. Labels and titles untouched.
- `llm.excerpt()` now starts at the first capitalised role heading ("About the role", "What you'll do",
  "Responsibilities" …; prose like "sizing the opportunity" ignored), else the start; still ≤ 1,000 chars. The cache
  key already hashes the excerpt, so changed excerpts get fresh answers. Test added. Suite: 330 passed, 1 skipped.
- One run, prompt v3 unchanged: `eval_golden.py --cap 3500 --golden data/golden_v2.csv --descriptions full
  --label v2set_prompt3_roleexcerpt` → **precision 92.7 % (≥ 80 ✓), recall 90.5 % (≥ 90 ✓), role accuracy 89.5 %
  (68/76; bar 90 % = 69/76 ✗ by one job)**; TP 76 / FP 6 / FN 8; 95 LLM calls' worth of titles.
- Decision (Claude, under the user's instruction above): **closed as "listing bars met, role accuracy one job short"**.
  The 8 wrong roles are adjacent roles (ml_engineer↔ai_llm_engineer↔mlops, 3 of them from rules); the job is still
  listed. No tuning on v2 errors — that would turn the only test into training data. Not an independent test.

**4.4 Cost estimate — passed.** Inputs (measured): ledger 20 → 68 calls, input 59,397 → 204,165, output 19,878 → 31,457
over the two golden-v2 runs = 48 calls for 240 ambiguous titles → 5.0 titles/call, 603 input + 48 output tokens per
title → **$0.000084 per ambiguous title** at $0.10/$0.50 per 1M (claude-api skill table). Ambiguous share 10.0 %
(2,884/28,878, stage 3.2); 50.5 titles with descriptions per seed company (14,330/284, stage 4.3b).
First full load: 300 companies ≈ 1,512 ambiguous titles ≈ 302 calls ≈ $0.13; 3,000 companies ≈ 15,117 ≈ 3,023 calls
≈ $1.28. Afterwards only new, uncached titles cost anything.
**`LLM_DAILY_CAP=3500`** appended to `.env` (covers the 3,000-company first load; worst case ≈ 3,500 × 5 × $0.000084 ≈
$1.47/day). Verified: `config.LLM_DAILY_CAP = 3500`. When the cap is hit, remaining ambiguous jobs stay unlabelled
until the next day — Day 5 must treat "unlabelled" as "not listed yet", never as "no".
Spend so far (ledger, 2026-12-16): 68 calls, 204,165 input / 31,457 output tokens ≈ $0.036, plus one call's unknown output.

## Day 5 — Pipeline — 2026-12-16 — all 5 stages passed

Pushed to GitHub first (user: "save it in the github"; repo still public by the user's choice): history scanned
(21 commits, `.env` never committed, 0 secret-pattern hits), `git push -u origin main` → new branch main.

**5.1 Registry seed — passed.** job_search's 373 entries already exclude the 5 wrong matches; 2 boards were listed
twice with different capitalisation (personio/hokify "Hokify"+"hokify", greenhouse/hubspot "HubSpot"+"Hubspot") →
merged → **371** in `backend/data/companies.json` and in `companies` (`inserted now: 371`; second run `inserted now: 0`).
Active 299 / watchlist 72. job_search region groups kept only as `job_search_groups` in the JSON.

**5.2 Ingest + store — passed.** `pipeline.py` (fetch 6 threads → rules → Workable/SR detail → Claude for ambiguous,
4 threads → normalise → insert/dedupe → expiry → `runs`). Rules-"no" never stored; LLM-unlabelled = retried next run.
Tests run against a separate database `dataijob_test` (production verified untouched: jobs=0, runs=0 after the suite).
Live `python -m dataijob.pipeline --once` (run 1, 7 min 40 s): fetched 20,289 = not_data_ai 18,342 + stored 1,628 +
duplicates 319 (sums exactly); 0 fetch failures; 299/299 active companies fetched.
DB: active **1,628** = run's `stored` 1,628; duplicate 319. classified_by rules 836 / llm 741 / cache 51.
Roles: ai_llm_engineer 459, research_scientist 251, data_engineer 149, ml_engineer 136, data_scientist 135,
data_ai_product_manager 133, data_ai_leadership 127, mlops_ml_platform 102, data_analyst 95, bi_analytics_engineer 41.
Regions: us_ca 1,058, uk_eu 477, other 81, apac 76, india 63, africa 21, remote_worldwide 12; no region 12; with
structured salary 492; without description 0; listed_at NULL 0.
LLM for run 1: 381 calls (ledger 68 → 449), input 1,154,970 / output 118,889 tokens ≈ **$0.17** — 35 % above the
4.4 estimate of $0.13 for 300 companies (more ambiguous titles than the 10 % rules share). Cap 3,500 not approached.

**5.3 Dedupe + listed_at — passed.** Tests: one active row for one job in 3 cities (location "Berlin | London | Paris",
countries DE/FR/GB) + 2 duplicate rows; first-fetch undated → listed_at NULL; later-run undated → listed_at = first_seen;
posted capped at first_seen; a seen duplicate keeps its twin active.

**5.4 Expiry — passed.** Tests: 3 runs of fetch errors → 0 expired; job missing once → still active, twice → exactly
that job expired; board that had jobs then returns empty / not_found → failed fetch (consecutive_failures 3), 0 expired.

**5.5 Worker loop — passed.** `worker.py` (session advisory lock 42420001, `runs` rows), backend `Dockerfile`,
Compose `worker` (DATABASE_URL → `postgres:5432`; REFRESH_HOURS from shell or .env). With `REFRESH_HOURS=0.05`:
run 2 13:32:59→13:34:54 and run 3 13:37:49→13:39:21 completed, 180 s apart; a second worker started by hand at
13:33:04 logged "lock held by another run, skipping". Runs 2–3 made 0 LLM calls (ledger stayed 449).

**Bug found in the live runs and fixed:** run 2 stored 12 new rows, all duplicates of run-1 jobs. Cause: identical
postings (same cache key) were split across the 4 LLM workers, sent twice, and Claude answered differently; the first
"yes" won the cache while a parallel "no" kept 2 Brex postings (and others) off the site until run 2. Fix: group
ambiguous candidates by cache key before splitting across workers (one key → one call → one answer); regression test
added. Suite: 281 passed, 1 skipped. Worker rebuilt and restarted with REFRESH_HOURS = 6 (13:43:58).

Observed, not fixed (efficiency): ~49 Workable/SmartRecruiters detail requests repeat every run for postings rejected
as not data/AI (they are not stored, so they look new each run). Unexplained: "seen_before" exceeds the job rows by 3
in runs 2 and 3 (1,950 vs 1,947; 1,962 vs 1,959); the 40 largest feeds have no repeated URLs, so the cause is
probably a repeated URL in a smaller feed — not verified.
Claude's answers vary for near-identical "Forward Deployed Engineer" postings (16 yes / 9 no across 25 descriptions) —
the classifier risk already recorded in PLAN.

## Day 6 — Company discovery I — 2026-12-16 — 6.1, 6.3, 6.4 passed; 6.2 partial

**6.1 Probe runner — passed.** `discovery/probe.py` (+ migration 004 `discovery_state`): slug variants from name,
website domain and job_search's own hints (`candidates.py`, read with `ast.literal_eval`, never executed); per-host
limits; each candidate saved as it finishes. Resume check: 15 seeds probed, re-run → "already probed 15; to probe 0".
Seed reproduction (definitions fixed before measuring: reproduced = same ATS + slug as job_search recorded; rate over
recorded boards still alive today): **339 / 348 = 97.4 %** (worst case with the 2 still-rate-limited Workable seeds
counted as failures: 339 / 350 = 96.9 %) ≥ 95 %. 21 recorded boards are gone since October; 9 mismatches are companies
with a second live board (Binance lever→greenhouse, Ramp ashby→greenhouse, Webflow, Visier …).

**6.2 YC candidates — PARTIAL (stopped by the user's request to finish now; resumable).** yc-oss list: 6,416 companies
(was 6,417 on 2026-12-14); decided: probe only status Active/Public (4,409) — inactive/acquired companies don't hire.
Probed **2,975 / 4,409**: found 679, empty 90, not_found 2,194, error 12. Found per ATS: ashby 412, greenhouse 125,
lever 50, smartrecruiters 29, personio 26, teamtailor 22, recruitee 14, lever_eu 1. Hit rate 25.8 % (found+empty).
Remaining 1,434 resume with: `uv run python -m dataijob.discovery.probe --source yc --keep-awake`, then `reverify`,
then `promote`.
Problems found and fixed during the run:
- Workable: 30 × HTTP 429 in the seed run, then 429 with `Retry-After: 0` for every request (temporary block). Fixes:
  429 waits Retry-After (0/missing → back off 5 s, 10 s … ≤ 30 s, 5 extra tries), Workable 1 request at a time ≥ 1 s
  apart, and **Workable excluded from YC probing** (≈ 13,000 guesses at 1/s); Workable boards come via 7.1 (known slugs).
- Throughput collapse (3–20 candidates/min): (a) every worker queued on the first ATS → per-candidate shuffled order
  (seeded by key); (b) **each new TLS connection reloaded the CA bundle: `load_verify_locations` ≈ 1.7 s CPU each**
  (cProfile: one not-found candidate 52.3 s wall / 13.6 s CPU). Fix: one shared SSL context in `ats.session()`;
  self-signed / wrong-host / expired badssl.com certificates still rejected; same candidate now 16.3 s / 0.1 s CPU.
  Also speeds up the 6-hourly pipeline (worker rebuilt).
- The PC slept at 16:00:54 UTC (Kernel-Power event 42) and resumed 19:00; the probe hung on dead connections →
  `--keep-awake` (SetThreadExecutionState for the process only; power settings unchanged).
- Teamtailor drops connections under bursts → 2 at a time, ≥ 0.15 s apart. Final pace ~20–30 candidates/min, limited
  by the network (requests 1–1.5 s; google.com took 9.9 s once).

**6.3 Identity check — passed.** `discovery/verify.py`: candidate's own domain on the board → accepted; distinctive
board-name match → accepted; short single-word names (≤ 6 letters) never accepted on a name alone; mismatched board
name → rejected. Regression test with job_search's 5 wrong matches, using board names fetched live (greenhouse/grey
"GREY ", greenhouse/remote "General Assembly Remote Jobs ", greenhouse/celonis "Celonis", greenhouse/carbon 404,
lever/copia no name) → all 5 rejected or needs_review. A test caught a bug (all-generic "Remote Inc" counted as
distinctive) — code fixed.
First pass left 315 of 693 YC boards in needs_review (185 Ashby: no board name, domain absent from descriptions).
Found: public board pages link the company site (legora/exa/kalshi on Ashby, palantir on Lever, prewave on Personio all
contain their domain) → board page added as evidence + `discovery/reverify.py`: 127 + 20 boards accepted on domain
evidence; random sample of 10 checked by eye, all correct. Held back correctly e.g. two YC "Clear" companies
(getclearapp.com, clear.in) vs greenhouse/clear = "CLEAR - Corporate".
YC identity now: accepted 546, needs_review 209, rejected 14.

**6.4 Relevance filter + registry — passed.** `discovery/promote.py`: active = accepted + (≥ 1 rules-data/AI title or a
YC AI/data tag; tag list read from the data, "Data Labeling" and "AI-Enhanced Learning" excluded); watchlist = accepted
without signal or empty; rejected/needs_review never added → `backend/data/discovery_review.json` (223 boards, incl.
non-YC). Idempotent (ON CONFLICT DO NOTHING). **Registry: 554 active / 332 watchlist** (seed 299 + 72; YC 255 + 260).
`companies.json` regenerated. Suite: 295+ passed.

Unverified / open: seed rows can't be identity-checked by domain (job_search kept no websites) — they keep their
October status; 223 boards await a human look; Ramp/Webflow/Visier-style second boards were not added for seed
companies (dedupe would merge their jobs anyway).

## Day 7 — Company discovery II — 2026-12-16 — PAUSED by the user (low battery)

**7.1 Common Crawl — passed (with a Lever caveat).** CDX still 504 (10.7 s). Parquet index CC-MAIN-2026-47: 300 warc
files; footer statistics show 9 contain an ATS key range (116 s); scan of those row groups (134 s total), 0 files unread
after retries (first attempt crashed on "Transferred a partial file" → per-file retries + unread-file report added).
Slugs: workable 3,730, greenhouse 3,183, personio 2,112, ashby 871, smartrecruiters 870, teamtailor 684, recruitee 644,
lever_eu 47 → `backend/data/cc_slugs_CC-MAIN-2026-47.json`. **jobs.lever.co has 0 URLs in CC-MAIN-2026-47, -43 and
-39** (checked directly; only jobs.eu.lever.co, help/status/hire hosts) — Lever main boards are not in Common Crawl; the
"≥ 1 Lever" check passes only via lever_eu (47).

**7.2 Probe CC slugs — PARTIAL.** 11,844 new slugs after skipping known boards; probed ~4,200 (found ~3,750: greenhouse
~2,990, ashby 723, personio ~273, lever_eu 46) before stopping. Personio began refusing connections at 5 concurrent
(000 after 11 s) and Teamtailor dropped connections when two probes ran → both paced (Personio 2 at a time, ≥ 0.25 s).
CC boards: identity "accepted" (slug read from the board's own crawled URLs), name = board display name or slug.
Remaining (incl. 3,722 Workable at 1/s) resume with `probe --source cc --keep-awake`.

**7.3 Curated lists — PARTIAL.** Pinned: gmberton/awesome-machine-learning-startups @ b5e8a97 (parsed 2,211 → 1,674
new), alexchalakov/awesome-generative-ai-companies @ 22730e9 (252 → 173), yanirs/established-remote @ 8048f6a (78 →
70); 1,917 candidates, ~80 probed before stopping. Resume with `probe --source lists --keep-awake`.

**Promotion after the partial probes:** registry **1,708 active / 3,239 watchlist** (cc 1,144 / 2,904; seed 299 / 72;
yc 255 / 260; lists 10 / 3); active by ATS: greenhouse 963, ashby 627, personio 36, lever 33, lever_eu 19, smartrecruiters
16, workable 6, recruitee 5, teamtailor 3. 230 boards await a human look.

**7.4 — NOT DONE.** Run 7 (manual, through the worker's advisory lock — a second launch correctly logged "lock held …
skipping") was stopped at the user's request (low battery) during fetching; nothing had been stored (active jobs still
1,632). `first_fetched_at` reset to NULL for the 310 companies first fetched in run 7 (otherwise their undated backlog
would later get listed_at = first_seen and flood "newest", D7); run 7 marked interrupted. Docker worker stopped so no
scheduled run starts. LLM_WORKERS raised 4 → 8 for the bigger registry (not yet exercised).
Known gap: Ashby/Lever/Personio CC boards are named by slug (e.g. "openai") until a display name is fetched.

## Day 7R — Package refactor — 2026-12-16 — all 5 stages passed

User: "run the chunks and continue … factor the refactoring in our plans". PLAN gained D20 (work order), D21 (chunked
network jobs, "@pause@"), D22 (package layout) and Day 7R. `probe --max-minutes` added (test: an expired time box
starts nothing and saves nothing).

**7R.1 Baseline — passed.** `pytest -q` → 315 passed, 1 skipped. Entry points: `python -m dataijob.{db, pipeline,
taxonomy, worker}`, `python -m dataijob.discovery.{probe, promote, reverify, common_crawl}`, 5 scripts, Docker CMD.

**7R.2 Move into packages — passed.** A script cut every top-level definition out of the old modules byte-for-byte
(with its preceding comments, via `ast` line spans) into: `core/` (config, db, dates, taxonomy), `sources/` (`http`,
`types`, `ats/<vendor>` × 8, `ats/detail`, `ats/_common`), `normalise/` (location, description, salary), `classify/`
(rules, prompts, ledger, llm), `pipeline/` (types, collect, label, store, expire, run, worker, `__main__`), `discovery/`
(+ `pacing`, `candidates`). Two deliberate edits only: `core/config.PACKAGE` one level up; taxonomy's `__main__` block
became `main()`. Old paths are aliases that put the NEW module object into `sys.modules`, so a monkeypatch through either
name patches the code that runs (verified `is` identity for all 8). `ruff --select F` clean; 315 passed, 1 skipped.
Watch line honoured with mutations: 429 wait forced to 0 → `test_429_waits…` FAILED; cap check disabled →
`test_no_cap_configured_refuses_to_call` (patches through the old `config` alias) FAILED; both mutations reverted and
verified (0 markers; suite 315 passed).
Incident: running each script with `--help` to check it executed them (they had no argument parser): `seed_registry`
rewrote `companies.json` with the 371-entry seed (DB untouched, inserted 0) and `build_golden_set` created a new
unreviewed `golden_titles.csv`. Repaired: `companies.json` restored from git (4,947), stray CSV removed, reviewed golden
file unchanged (`git diff --quiet`). Prevention: all four scripts now print their docstring and exit on `-h/--help`.

**7R.3 Imports at their new homes — passed.** 5 internal imports + 13 test/script files repointed; grep finds no
internal import of an alias; 2 pre-existing unused imports removed (test_compensation); all 53 modules import in a
fresh process (no cycles); 315 passed, 1 skipped.

**7R.4 Live + Docker — passed.** Through `sources.ats.fetch`: greenhouse/databricks 778, ashby/openai 905,
lever/palantir 312, workable/huggingface 7, recruitee/bunq 20, personio/prewave 8, smartrecruiters/Nexthink 56,
teamtailor/career 13; unknown slug → not_found. First image build failed (Docker VM DNS: "lookup registry-1.docker.io:
no such host"; Windows resolved it and the registry answered 401); retry built. In the NEW image: `migrate` → applied 0,
exit 0; `dataijob.worker is dataijob.pipeline.worker` → True; 9 fetchers. Worker service left stopped.

**7R.5 Docs — passed.** No stale module paths in `src` (only "moved from sources/ats.py in Day 7R" provenance notes).

**Day 7 chunk 1 (Common Crawl, 20 min):** cc probed 4,217 → 5,943 of 11,844; promotion re-run afterwards.

**Correction (2026-12-17) to Day 2 / 2.2 and Day 6.1:** "Personio `ottonova` and `adverity` … no longer resolve on
.com or .de" was partly WRONG. Root cause found on 2026-12-17: Windows `getaddrinfo` returns [Errno 11002] (temporary
failure) under load on this network, and the Personio fetcher treated any connection error as "not on this TLD". Re-check
after adding DNS retries: `ottonova` → **found**; `adverity` → not_found. The 6.1 "21 recorded boards gone" count may
include other such false negatives. Fix: `sources/http.get_resolving` retries temporary DNS failures (3 s, 6 s, 12 s) for
every fetcher; Personio uses it before concluding a TLD is absent (tests added).

**Decision (user, 2026-12-17): move to Day 8.** (Day 8 entry below.) Day 7 left open, recorded as DEFERRED (not done): 7.2 Workable
remainder (~3,100 CC boards; Workable allows ~1 request / 4 s), 7.3 lists (~1,400 of 1,917 left; ~12/min with
Teamtailor/Recruitee serialised), 7.4 (full run + region report — after Day 8 so it includes aggregator jobs).
Registry at this point: 2,264 active / 6,547 watchlist.

## Day 8 — Keyless aggregators — 2026-12-17 — 8.1, 8.2, 8.3 passed; 8.4 pending (combined with 7.4)

User: "while the rest of day 7 test runs, lets quickly finish day 8". List chunks kept running in the background
(lists chunk 3 after the DNS fix: full 20 min, 1 error, 75 boards found; registry 2,326 active).

**8.1 Terms review — passed.** Pages read by fetch for all 14 job_search aggregators; verbatim quotes, URLs and
decisions in `backend/data/aggregator_terms.md`. **allow:** himalayas ("You can show the jobs on your own job board, site
or app without asking us first."; credit + link; never pass on to other boards/Google Jobs; remove expired; ≤ 60/min),
remoteok ("Please link back (with follow, and without nofollow!) to the URL on Remote OK and mention Remote OK as a
source"). **undecided (user):** remotive ("Please do not submit Remotive jobs to third Party websites …"). **deny:**
4dayweek ("do not use the Results to build, train or populate a competing job board"), hn_whos_hiring; unreadable →
deny: weworkremotely, jobicy, techcabal (403), workingnomads, landing_jobs (404), hotnigerianjobs (302→404), arbeitnow
(DNS failure while fetching); unclear → deny: arbeitsagentur (no official API), myjobmag (no listing clause).
Migration 005: `sources` rows with `terms_decision`, `link_follow` (true only for remoteok), `jobs.expires_at`.

**8.2 Port allowed aggregators — passed.** `sources/aggregators/{himalayas,remoteok}.py` (new package layout), captured
fixtures (2026-12-17), `tests/test_aggregators.py`: one test per enabled source + "only terms-approved sources are
registered" + Remote OK shape change → FetchError (not empty). Remote OK: element 0 (legal) skipped; job URL = the
Remote OK page (link-back). Himalayas: cursor paging ("Cursor pagination is now available and is the preferred way").
Found live: Himalayas caps `limit` at 20 (asked 100, response echoed 20) — first live run silently got 400 jobs, not 2,000.
Fixed: 20 per page, target 2,000, ≤ 120 pages, 1.1 s apart; a page-size change at the source is now printed.

**8.3 Cross-source dedupe — passed.** Aggregator jobs stored as `snippet` (≤ 300 chars), `company_id` NULL,
`source` = aggregator key. The company's own board wins in both orders: ATS first → aggregator row duplicate; aggregator
first → the later ATS job becomes the active row and the aggregator row is demoted (`replaced_aggregator_copy`).
Source expiry: already-expired postings never stored; stored ones expire once `expires_at` passes (a separate expiry
parser — `dates.parse` rejects dates > 2 days ahead, which would have meant Himalayas jobs never expire). A failing
aggregator expires nothing (D12). 5 new pipeline tests (test DB); `sources` truncated in the test fixture so no test can
reach a real aggregator. Mutation: takeover disabled → `test_aggregator_first_then_company_posting_takes_over` FAILED;
restored. Suite: **329 passed, 1 skipped**.

**8.4 Full run with aggregators — PENDING (same run as 7.4, when on power).** Live aggregators-only runs
(`pipeline --once --aggregators-only`, new flag; company jobs untouched because expiry only applies to fetched sources):
run 8 (before the page-size fix) fetched 500 → 27 stored; run 9: himalayas fetched 2,000 → 85 stored, **10
duplicates** of existing jobs; remoteok 100 fetched → 0 new (4 seen). 0 unhandled exceptions. The full
registry + aggregators run (30–60 min, ~$1–2 LLM) closes 8.4 and 7.4 together.

Front-end obligations recorded for Day 10–11: aggregator jobs show "via Himalayas" / "via Remote OK" with a link to the
source job; Remote OK links WITHOUT nofollow (`sources.link_follow`); no JobPosting markup for snippet jobs (D11 and both
sources' terms); no Remote OK logo.

## Day 9 — Public API — 2026-12-17 — 9.1, 9.2, 9.3, 9.4 passed

Done while the 6.2 / 7.2 probes ran (local code only, no network). `backend/src/dataijob/api/app.py`.

**9.1 Endpoints — passed.** `GET /jobs` (q → `websearch_to_tsquery('simple')` on `search`; role, seniority, region,
country, remote, salary_min, company; keyset cursor on (listed_at, id), limit 1–50, default 20), `GET /jobs/{id}`,
`GET /facets`, `GET /meta`, `GET /healthz`. Unknown taxonomy values, bad country codes, bad cursors → 400/422.
Read-only: migration 006 creates `dataijob_read` (NOLOGIN, SELECT on jobs/companies/sources/runs — no new secret);
every API connection runs `SET ROLE dataijob_read` + `default_transaction_read_only` + 5 s statement timeout.
Decided: `salary_min` compares the posting's own figures without currency conversion (D9 keeps salaries as stated);
`company` is a substring match. `/jobs/{id}` adds description, apply_url (falls back to the posting URL), status,
expired_at, dup_of and aggregator attribution (`text`, `follow` from `sources.link_follow`).
Tests `tests/test_api.py` (test DB, 22): every filter narrows (8 filters + one combination that empties), order is
`listed_at DESC NULLS LAST, id DESC` with id tie-break, expired never in `/jobs`, cursor paging visits all 7 active jobs
exactly once including the NULL tail, `/meta` skips a run with an error, facets list all 10 roles (0 counts kept),
the read role's UPDATE raises InsufficientPrivilege. Mutations: `NULLS LAST` removed → order + cursor tests FAILED;
status filter removed → order test FAILED; both restored. `httpx` added as a dev dependency (TestClient).

**9.2 Performance — passed.** Real DB (2,085 job rows, 1,744 active), `EXPLAIN ANALYZE`:
| query | plan | time |
|---|---|---|
| first page, no filter | Index Only Scan `jobs_listing` | 2.3 ms |
| text "machine learning" | Index Scan `jobs_listing` + filter | 235 ms cold, **1.1–1.6 ms** warm |
| text "snowflake dbt" (rare) | Bitmap Index Scan `jobs_search` (GIN) + top-N sort | 2.7 ms warm (55 ms first) |
| region uk_eu + role data_engineer + remote | BitmapAnd `jobs_role` × `jobs_regions` | 16.1 ms |
| company ILIKE '%data%' | Index Scan `jobs_listing` + filter | 15.6 ms |
No Seq Scan on `jobs`. Only the first cold-cache text search exceeded 100 ms (235 ms); repeated it is ≤ 2 ms.

**9.3 Expired detail pages — passed.** Test: expired job → 200, `status: "expired"`, `expired_at` set; unknown id → 404.

**9.4 API in Compose — passed.** `api` service (same image, `uvicorn dataijob.api.app:app`, 127.0.0.1:8000);
CORS only for `SITE_URL`, none while it is empty. `docker compose build api` → built; `docker compose up -d --no-deps
api` (worker left stopped). `curl localhost:8000/meta` → `{"last_run_finished_at":"2026-12-17T12:49:59.346056+00:00",
"last_run_id":9,"active_jobs":1744}`; SQL: run 9 finished 2026-12-17 12:49:59.346056+00 — equal; active 1,744 — equal.
`/jobs?role=wizard` → 422. Suite: **352 passed, 1 skipped**; ruff F clean.

## Days 6–7 remainders — 2026-12-17 (afternoon)

Ran beside the Day 9/10 code work (no shared hosts: YC excludes Workable, CC remainder was Workable after its 20
Teamtailor/Recruitee slugs). Logs in `backend/logs/` (git-ignored).
- **6.2 YC — complete.** Chunk 1 (14:32): watchdog stopped it after 3.1 min without a save (errors 4 → 11, slow
  network); process stopped by PID, restarted (15:26 local), resumed at 3,658 → `done: found 61, error 5, not_found 664,
  empty 20`. YC totals: **found 841, empty 133, not_found 3,432, error 5** (4,411 rows; 4,408 candidates today).
- **7.3 lists — complete.** 879 never-probed candidates (3 lists, commit hashes in the log) → `done: found 261,
  not_found 570, empty 35, error 13`. List totals: found 552, empty 75, not_found 1,086, **error 116** (retry pending).
- **7.2 CC — 1,274 Workable slugs left.** Chunk ran 1,892 → found 1,120, empty 746, error 16, not_found 10; then the
  PC **slept 16:55 → 19:50** (Kernel-Power 42 "Application API" after a power-source change at 16:50; on battery since)
  and the watchdog stopped the chunk on wake ("no result saved for 174.7 min"). CC totals: found 8,199, empty 1,553.
- **reverify:** first run while two probes were live → "board page unavailable: 344" of 408; a random 8 fetched by
  hand all returned 200 → contention, not real. Rerun alone: **unavailable 20 of 405, changed 9**; identity: accepted
  11,102, needs_review 584, rejected 30.
- **promote:** added active 399, watchlist 1,733 → **registry: active 2,725, watchlist 8,287** (D16 aim 3,000: not
  reached; reported as is). 2,426 active companies never fetched (next full run is their first fetch, D7).
  426 boards for an optional human look in `discovery_review.json`.

## Day 10 — Website I — 2026-12-17 — 10.1, 10.2, 10.3, 10.5 passed; 10.4 built, its live check waits for the full run

unvibe skill loaded at the start (D19).

**10.1 Scaffold — passed.** Versions read with `npm view` and pinned exactly: next 16.5.3, react / react-dom 19.3.1,
typescript 7.0.2, @types/react 19.3.4, @types/react-dom 19.3.0, @types/node 26.6.12 (later: @fontsource
atkinson-hyperlegible-next 5.3.1, ibm-plex-mono 5.3.2, server-only, @playwright/test). Written by hand, not from
create-next-app (its template imports Geist). `npm run build` → success; font grep (`inter|geist` in src) → no hits.

**10.2 Design brief — approved by the user.** First DESIGN.md (dense rows, "departures board") + sample page. User
asked for browse tabs as separate pages and one bordered, more colourful card per job (two reference screenshots),
keeping the palette; second sample built with real jobs; user: **"yes go ahead with this and build it carefully"**.
DESIGN.md now records the brief, the approval, five job-family colours with computed ratios, and the accent budget.

**10.3 Tokens and components — passed.** `src/app/globals.css`: tokens by job (light + designed dark), type scale in
rem (body 17 px), spacing 4…160, radii 6/12, reduced-motion rule. Fonts self-hosted from `src/fonts` (OFL texts
copied) via `next/font/local`, `display: swap`, body face preloaded. Components: JobCard, Finder (search + filters),
BrowseAside, Pager, EmptyState, closed-job notice (in the job page), FreshInk, Tabs, RelativeTime, Icon.
`node scripts/contrast.mjs` → **all 56 pairs pass** (lowest: `--line-strong` on `--bg` 3.31:1, UI minimum 3; lowest
body pair `--sc` on `--sc-tint` 5.27:1); exit 0. `grep -rnE "#[0-9a-fA-F]{3,6}\b" src/components` → no hits.
unvibe code scan over `src`: only two `outline: none`, both replaced by a ring on the wrapper (`.field:focus-within`,
`.card:has(.card-link:focus-visible)`) — justified.

**10.4 Job list — built; live check pending.** Home = newest first with "N open roles, updated N min ago" (`/meta`,
kept true client-side). API data revalidates every 300 s (`fetch` `next.revalidate`); list pages render per request;
build output shows no page frozen at build time. Fresh ink: jobs listed since the browser's previous visit
(localStorage, nothing sent). **Check not yet observed**: needs a pipeline run that adds a job, then its appearance at
the top within 5 min — done together with the 7.4/8.4 full run.

**10.5 Filters and search — passed.** Filters are URL parameters with slugs (`?role=data-engineer&region=uk-europe`):
q, role, seniority, region, country, remote, pay (salary known), company. Pages: `/`, `/today` (24 h), `/this-week`
(7 days), `/remote`, `/roles`, `/regions`, `/countries`, `/companies`, `/about`, designed 404 and error page.
API additions for them: `since`, `has_salary`, `total` (whole result), `GET /companies`, card `summary` (from the role
heading, 220 chars; paragraphs kept apart without touching the classifier excerpt). `npx playwright test` →
**20 passed**: each of 7 filters applied through the page's own form changes the URL and the shown count equals the
API total for the same parameters (and narrows the list); empty state names each filter with a remove link;
pagination gives 20 new jobs ("21–40"); no horizontal scroll at 390 px on 11 pages.

Found and fixed while checking:
- Desktop list misaligned with the header (`.layout` padding overrode `.wrap` gutters); phone home 431 px wide in a
  390 px viewport (long country names in a grid cell) — both fixed, then 0 px overflow on every page.
- First search after a restart → API 500 "canceling statement due to statement timeout": the result count for a common
  word seq-scanned and detoasted every stored tsvector (26 MB TOAST; 88 ms warm). Count now runs with
  `SET LOCAL enable_seqscan = off` (GIN, ~15 ms). Designed `error.tsx` added so a slow API never shows a raw error.
- "VP, Data Center Solutions" (HVAC company, via Himalayas) was listed as data leadership. Rule: "data center/centre"
  is neutralised before matching (tests added; golden/rules suites pass). The one live row (id 1967, not referenced
  by any duplicate) deleted; the next run will not store it again (rules say no).
- Moving the role-heading excerpt into `normalise.description` was proven neutral: the 4.3c eval re-ran from cache
  with **0 LLM calls** and identical metrics.
Job detail (`/jobs/[id]-[slug]`) built now so cards have a target (11.1 content per policy, closed notice, Apply with
nofollow unless the source's terms ask for a followed link); its Playwright check stays with 11.1.
Backend suite **357 passed, 1 skipped**; ruff clean; tsc clean.

## 2026-12-18 — layout, refresh interval, logos stage (user requests)

- **Layout (user: "i told you yesterday to arrange my work … i didnt see the frontend folder").** Day 7R had split the
  backend into packages, but two things hid it: the frontend folder was named `web/`, and 8 alias modules from 7R
  (`classify_llm, classify_rules, compensation, config, dates, db, taxonomy, worker`) still sat at the package top.
  Done: `git mv web frontend`; aliases deleted; Dockerfile CMD → `python -m dataijob.pipeline.worker`; commands in
  PLAN / GUARDRAILS / DESIGN / docstrings / handoff → `dataijob.core.db`, `dataijob.core.taxonomy`,
  `dataijob.pipeline.worker`; PLAN "Layout" rewritten as a backend/ + frontend/ tree. Verified: pytest **357 passed,
  1 skipped**; ruff clean; `python -m dataijob.core.db migrate` → 0 applied; taxonomy export OK; pipeline `--help` OK;
  `import dataijob.worker` → ModuleNotFoundError (gone, as intended); `docker compose build worker api` → built; in the
  worker image `import dataijob.pipeline.worker` OK; frontend `rm -rf .next && npm run build` OK; Playwright
  **20 passed** from `frontend/`.
- **Refresh every 30 min (user).** `.env` REFRESH_HOURS=0.5 (verified `config.REFRESH_HOURS = 0.5`, also inside the
  worker image). The worker sleeps after a run ends, so a run longer than 30 min never overlaps the next. D8 updated.
  Worker service **left stopped** (laptop on battery); user: test 10.4 **tomorrow**, not today.
- **Company logos (user).** New PLAN stage 11.7: logo from the company's own (identity-accepted) ATS board page, else
  the site's touch icon/favicon; cached in our DB and served from our host; initials as fallback.

## Day 11 — Website II and SEO — 2026-12-18 — 11.1, 11.3, 11.4 passed; 11.2 passed locally (Google test needs a domain)

Before Day 11: the plan-to-stages skill gained step "3b. Arrange the project layout, and finish every restructure",
rule 7 and a "Project layout" template (user request: make today's layout work the skill's format).

**11.1 Job detail — passed.** `npx playwright test tests/job-detail.spec.ts` → 3 passed: a full job (redirected from
`/jobs/<id>` to `/jobs/<id>-<slug>`) renders > 300 characters, Apply link `rel` has nofollow + noopener, Pay row shown;
a snippet job renders ≤ 300 characters and "Read the full posting on <host>"; an unknown id → 404 page. Closed-job
notice is built but **not observed**: no job has expired yet.

**11.2 JobPosting JSON-LD — passed locally; Rich Results Test pending a public URL.** Rules read from Google's
JobPosting docs (developers.google.com/search/docs/appearance/structured-data/job-posting, 2026-12-18; page shows no
"last updated" date): required datePosted, description (HTML), hiringOrganization, jobLocation with addressCountry,
title; TELECOMMUTE only for 100 % remote, with applicantLocationRequirements (then jobLocation not required);
validThrough only when the expiry is known; single-job pages only; markup must be visible on the page; no expired jobs.
`lib/jobposting.ts` maps real columns only and returns *no markup* when a required value is missing: not active,
snippet (D11), no `posted_at` (never first_seen), no country. Hybrid jobs are not TELECOMMUTE. `<` escaped in the
script JSON. Coverage (SQL): **1,598 of 1,632 active full jobs** get markup; 34 have no country; 0 lack posted_at.
`tests/jobposting.spec.ts` → 2 passed (3 jobs: one remote, one with salary, one on-site/hybrid — required fields,
datePosted = the API's posted_at, unitText in HOUR/DAY/WEEK/MONTH/YEAR, salary visible; snippet job has none).

**11.3 Landing pages — passed.** `/<role>-jobs`, `/remote-<role>-jobs`, `/<role>-jobs/<region-slug | country-name-slug>`
(country "india" yields to the India region page). API `GET /landings` lists only combinations with ≥ 1 active job.
`node scripts/check-landings.mjs` → **559 routes** (role 10, remote 10, role×region 62, role×country 477),
**0 failures, 559 unique titles**, every page ≥ 1 job card; 10 empty role×region combinations + 2 invalid paths →
404. Role links on /roles and in the sidebar now point at the landing pages.

**11.4 Sitemap and robots — passed.** Index `/sitemap.xml` → `/sitemaps/pages.xml` + `/sitemaps/jobs-N.xml` (≤ 50,000
each; API `GET /sitemap-jobs`). D17 held: **no SITE_URL → `/sitemap.xml` and shards 404** ("SITE_URL is not set …"),
robots.txt has no Sitemap line (`Allow: /`, `Disallow: /*?*cursor=`). Count check run with a throw-away
`SITE_URL=http://localhost:3000` on the test server only (not written anywhere): `node scripts/check-sitemap.mjs` →
shards 2; **urls 2,311 (jobs 1,743, pages 568)**, all unique. SQL: **1,743 active jobs** — equal; pages 568 = 9 static
+ 559 landing pages — equal. Server restarted without SITE_URL afterwards.

Incident: a stray `python -` in one command waited on stdin and held the shell for 3 min; found by PID
(`python.exe -`), stopped; the edit it blocked then applied exactly once (checked by grep). API tests: 28 passed.

**11.7 Company logos — built and checked on a sample; full fetch with the on-power batch.** Where each ATS keeps the
company logo was read off live boards (2 per ATS), not assumed: Greenhouse `.../external_greenhouse_job_boards/logos/`,
Ashby `logoSquareImageUrl` in the page data, Lever `lever-client-logos`, SmartRecruiters `sr-company-logo-prod`,
Workable `/accounts/<id>/192x192/`, Personio `assets.cdn.personio.de/logos/`, Teamtailor `favicon_apple`;
Recruitee boards have none. Rejected on purpose: vendor icons (Ashby, Workable, SmartRecruiters), banners
(Databricks og:image, Ashby social card), SVG. Fallback: the company website's apple-touch-icon (540 of 2,725 active
companies have a website). `discovery/logos.py` (+ migration 007 `company_logos`, Pillow 13.0.0): PNG ≤ 128 px,
aspect 0.4–3.5, stored once, re-checked after 30 days; API `GET /logos/{id}` + `logo_id` on jobs; the site serves it
at `/logos/<id>` (own host). Live sample, 5 random active companies per ATS (45): first pass found Lever serves logos
as `application/octet-stream` and wordmarks (~3:1) were rejected — both fixed (content sniffing; ratio 3.5);
**25 logos ok** (board 18, site icon 7), others none (SVG-only, no logo on board, no website). Contact sheet of all
25 checked by eye against names: all belong to their boards ("AIS" shows "Advansys": board slug `advansys-is`,
board name "AIS" — correct). Tests: `test_logos.py` 19 passed; API 29 passed; Playwright `logos.spec.ts`: logo
rendered from `/logos/<id>` and **the only host requested is localhost:3000**. Full run:
`uv run python -m dataijob.discovery.logos --keep-awake --max-minutes 20` (≈ 5,500 requests; Workable 4 s gap).

**11.5 Performance and accessibility — PARTIAL.** Lighthouse 13.9.0 (pinned), Playwright's Chromium 1259, mobile
preset, production build. Canonical URLs were relative (SEO 92 on the job page) → `metadataBase` from SITE_URL; with a
throw-away `SITE_URL=http://localhost:3000`: canonical absolute, **SEO 100 on all three**. **Accessibility 100 on all
three.** Performance: default CPU ×4 → home 71, filtered 70, job 87 (TBT 0.5–2.8 s, LCP ≤ 2.0 s, CLS 0); this laptop's
benchmarkIndex varied 597–1,119 between runs (on battery). Calibrated CPU ×1 → **99 / 100 / 100**. The ≥ 90 bar is met
only under calibrated throttling, so 11.5 is recorded as partial: re-measure with PageSpeed Insights on the real host.
JS shipped ≈ 140 KB (React/Next runtime); most UI is server-rendered.

**11.6 Unvibe audit and finish — checks pass; waiting for the user's sign-off on the screenshots.**
(1) `bash frontend/scripts/unvibe-grep.sh` → "clean (2 justified outline:none)", exit 0 (both: the ring is drawn on
the wrapper). The script's first version matched curly quotes and en dashes (a byte-wise `[·•]` class in Git Bash
grep); fixed to `·|•`, self-tested with a planted middot (caught). (2) `node frontend/scripts/contrast.mjs` → all 56
pairs pass. (3) `--accent` used for: ::selection, focus rings (2), the wordmark's "job", the primary button, the pay
checkbox, fresh-ink dates — inside the DESIGN.md budget. (4) Screenshots 1440 and 390 px of home, a filtered list, a
landing page, a full job, a snippet job and the 404 (no job has closed yet, so no closed-job screenshot). Found and
fixed from the screenshots: on pages that fix filters (landing pages) the 4-column search grid left an empty column
→ flexible row. Finish items added: favicon `app/icon.svg`, theme-color (both schemes), share image
`/opengraph-image` (1200×630, flat band colour, self-hosted fonts; viewed), ::selection, designed 404 and error page,
reduced motion. Playwright **26 passed** after the fix.

**11.6 sign-off (user, 2026-12-18):** "move to day 12, approved!" → 11.6 passed.

## Day 12 — Full stack and keyed aggregators — 2026-12-18

**12.2 Source health — passed.** Migration 008: `companies.watchlist_reason`, `companies.last_attempt_at`,
`jobs.expired_reason`, view `source_health` (companies + aggregators: failures, last ok, last attempt). A company
whose board fails **5** runs in a row → `watchlist` / reason `failures`. Two gaps the plan did not name, closed on
purpose: (a) a watchlisted company is never fetched, so its jobs would stay listed forever → its active jobs close as
`expired_reason = 'source_unreachable'`; (b) with a 30-min refresh, 5 failures is ~2.5 h of outage → such companies
are retried once every 24 h; when the board answers they return to `active` and their still-posted jobs reopen.
Test `test_company_is_watchlisted_after_5_failed_runs_not_before_and_recovers` (runs 1–4: still active, job still
listed; run 5: watchlisted, job closed; not retried within 24 h; retried after 25 h → active, job reopened) + view
test. Mutation: threshold 5 → 4 → the test FAILED; restored.

**12.3 Backups — passed.** `backend/scripts/backup.sh` (pg_dump -Fc inside the postgres container → backend/backups/,
git-ignored, newest 14 kept) and `restore_drill.sh` (restore into a separate `dataijob_restore_drill` DB, compare,
drop). Git Bash rewrote the container path `/tmp/…` to a Windows path on the first try → `MSYS_NO_PATHCONV=1`.
Run: dump 5,135,520 bytes; **live 1,743 active / 2,084 jobs / 11,012 companies / 9 runs = restored 1,743 / 2,084 /
11,012 / 9** → "active job count matches". `.gitattributes` keeps `*.sh` LF for fresh Windows clones.

**12.4 Keyed aggregators — gate passed; no source built (no keys).** ADZUNA_APP_ID/KEY, CAREERJET_AFFID, JOOBLE_KEY
all empty (checked without printing). A run logs each missing key and carries on; a key without a built source logs
"key present, source not built yet". Test passes. Live `pipeline --once --aggregators-only` (run 10): log lines
`aggregator adzuna skipped: no key (ADZUNA_APP_ID, ADZUNA_APP_KEY)`, careerjet, jooble; `skipped_no_key: 3`; the two
allowed boards fetched 2,100 → **98 new jobs stored**, 4 duplicates. Building Adzuna/Careerjet/Jooble waits for keys
+ an 8.1 terms entry each.

**Registry loader (found while preparing 12.1).** A clean install had no way to fill `companies` from
`backend/data/companies.json` (`scripts/seed_registry.py` rebuilds from job_search, which a clone does not have).
`core/registry.py load`: inserts missing (ats, slug) only — never overwrites later database state; validates rows;
the worker runs it after migrating. Tests 3 passed; on the dev DB: in_file 11,012, inserted 0, in_table 11,012.
Backend suite: **385 passed, 1 skipped**.

**12.1 Compose end to end — passed on a 15-company smoke install; the unlimited first run goes with the on-power
batch.** Added: `frontend/Dockerfile` (Next standalone, node:24-slim, non-root), compose `frontend` service
(`API_URL=http://api:8000`, SITE_URL passed through), host ports `PG_PORT/API_PORT/WEB_PORT`, worker knob
`RUN_COMPANY_LIMIT` (empty = all). Pages that fetch at build time (/roles, /regions, /countries, /companies) now render
per request (a Docker build has no API). Clean clone (`git clone` of e5574ec into the scratchpad, `.env` copied),
separate project `-p dataijob-e2e` with its own volume: first attempt on ports 55433/58000/53000 → "bind: forbidden"
(58000 sits in a Windows-reserved range 57964–58063, `netsh … excludedportrange`) → 15433/18000/13000. Recreating
postgres for the port change killed the worker's first run (AdminShutdown) — the worker restarted itself
(`restart: unless-stopped`). Observed: `registry: {'in_file': 11012, 'inserted': 11012, 'in_table': 11012}` →
`run 2 finished` 21:31:58 → 21:35:10 UTC: fetched 2,861, stored **157**, skipped_no_key 3; API `/meta` →
active_jobs 157, last_run_id 2; site `GET /` → 200 with **20 job cards** ("Data Engineer II (Remote US)", …). Torn down
with `down -v --rmi local` on the e2e project only; `dataijob_pgdata` and the dev containers untouched (listed after).
Noticed: "Supply Chain Analyst - Senior" listed as a data job (LLM decision on an ambiguous "analyst" title) — the
known precision gap of 4.3c, not changed today.

**12.5 Hand-over — passed.** `README.md`: what it is, the backend/frontend tree, run (Docker only), each `.env`
setting, configure, rotate keys, add a company, add a job source, backups, develop. The 12.1 smoke install above
followed only the README's commands (copy `.env`, `docker compose up -d --build`, the documented port and limit
settings). Found while writing it: `companies.json` is copied into the worker image, so adding a company needs
`docker compose up -d --build worker` (README says so). `.env.example` brought up to date (LLM_DAILY_CAP 3500,
REFRESH_HOURS 0.5, RUN_COMPANY_LIMIT, ports).

## On-power batch — 2026-12-18 (laptop reported on battery: PowerOnline False, 96 % → 90 %; run in 20-min chunks per D21)

- Bug found: `probe --source lists` skipped every domain already in `discovery_state`, **including error rows**, so
  the 116 list errors could never be retried ("new candidates 0"). Fixed: only non-error domains are skipped.
  Retry chunk: 113 candidates → found 4, empty 1, not_found 103, error 5.
- Workable remainder chunk 1 (10:46): found 218, empty 128, not_found 2, error 7 (the 7 are old Recruitee 403 /
  Teamtailor bad-RSS boards re-tried, not Workable); deferred 935. Chunk 2 started.

**Batch, continued (2026-12-18).** Workable remainder done in 5 chunks (7.2 complete: CC found 8,957, empty 2,070,
not_found 808, error 7 dead boards). reverify (unavailable 18, changed 0) → promote: +143 active, +1,135 watchlist →
**registry 2,868 active**. `docker compose up -d --build` at 11:47 UTC (worker, api, frontend); keep-awake holder
started (laptop on battery the whole time, PowerOnline False).

**Run 11 (first full run, 11:52:01 → 12:32:34 UTC, no run error):** fetched 245,025; not_data_ai 223,734; **stored
9,091**; duplicates 3,759; expired 82; fetch_failed 7 (6 boards emptied/vanished after having jobs + 1 Workable 429);
detail_fetched 300, detail_deferred 13,124; unlabelled 6,561 (see bug 1). LLM today: 1,233 calls, 3,681,938 in /
351,333 out tokens (≈ $0.54). Active jobs **10,816** (full 10,640, snippet 176).

**10.4 — passed.** run 11 `finished` 12:32:34 UTC; site at 12:33:15 still showed 1,841 (cache); at **12:37:23 UTC
(4 min 49 s)** `GET /` showed "10,816 open roles" and the top card was job 9738 "Data Engineer" = the DB's newest
(`ORDER BY listed_at DESC NULLS LAST, id DESC`). No deploy.

**7.4 — passed.** `scripts/region_report.py` → `backend/data/region_report.md` (run 11): remote worldwide **40
(low, < 50)**, US+Canada 5,292, UK+Europe 3,347, Africa 281, India 757, APAC 1,085, other 986, no region 180.
Aggregator focus for "remote worldwide".

**8.4 — passed.** Run 11 row: error NULL; per-source counts for 2,875 sources (himalayas fetched 2,000 / stored 81 /
duplicates 17 / expired 81; remoteok fetched 100 / stored 1; adzuna, careerjet, jooble skipped_no_key); 0 unhandled
exceptions; **duplicates 3,759 > 0**; replaced_aggregator_copy 34.

Bugs found by run 11 and fixed (tests added; suite **386 passed, 1 skipped**):
1. Three Claude calls used 4,059 / 4,118 / 4,202 input tokens (ceiling 4,000); the ceiling *raised*, which stopped a
   whole labelling thread → 6,561 titles unlabelled. Now: the billed call is ledgered, its answers dropped, the other
   batches continue; `BATCH_CHARS` 6,000 → 4,500 (the role-heading excerpts are denser text). The test that expected a
   raise was changed deliberately (what it protects — ledgering, no trust in an over-ceiling answer — is unchanged).
2. Jobs whose detail fetch was deferred were stored **without a description**, and later runs fetched details only for
   NEW jobs → 3,087 live Workable/SmartRecruiters jobs would never get text. Now every run backfills them, newest
   first, with the detail budget left after new jobs; the detail reference is rebuilt from the stored URL (Workable
   `/j/<SHORTCODE>`, SmartRecruiters `api.smartrecruiters.com/v1/companies/<slug>/postings/<id>`, both checked live).
   `DETAIL_CAP_PER_RUN` 300 → 600 (~12 min sequential, inside the 30-min cycle).
Worker rebuilt and restarted with both fixes; its start-up run (12) retries the unlabelled titles and starts the backfill.

**Logos (11.7 full fetch), 2026-12-18 12:41–.** First chunk (all ATS but Workable, 6 workers) reached 1,400 / 2,419
fast, but results turned to "none" in a row: **Greenhouse answered HTTP 403 (919-byte bot page) to its board pages**
(`job-boards.greenhouse.io/<slug>`), while its job API (`boards-api.greenhouse.io`, used by the refresh) still answered
200 — the pipeline is not affected. The logo code recorded a 403 page as "no logo" (silent failure, 30-day re-check).
Fixed: a 403 / 429 / 5xx board page → `error` (retried next run); Greenhouse pages paced ≥ 1 s apart; test added
(logos 20 passed). Process stopped by PID; today's 788 Greenhouse "none" rows reset to `error` for re-check.
Resumed with `--exclude-ats workable greenhouse`; Greenhouse and Workable follow later.
Greenhouse block lifted ~13:10 UTC (board page 302 → company careers site). Second finding: many Greenhouse boards
now redirect to the company's own careers site (robinhood → careers.robinhood.com), so no Greenhouse logo exists there.
Fallback added: when the company's own board redirects off the ATS host, the destination's apple-touch-icon is used
(the company chose that redirect). Test added (logos 21 passed); 114 rows re-queued. Contact sheet of 18 random new
site-icon logos checked by eye: all correct (Faire, Unqork, Mixpanel, ALO, Instacart, Zipline, SumUp, HackerRank,
Figma, Scandit, N26, Apptronik, Descript, Prospa, C3 AI, Sendbird, Airbnb, Overwatch). Wide wordmarks (4:1–9:1)
stay rejected on purpose: unreadable in a 56 px badge; initials instead.

**Run 12 (12:41:37 → 13:10:14 UTC):** stored 1,323, duplicates 544, expired 148, detail_fetched 600,
detail_deferred 7,245, **no over-ceiling errors and no unlabelled titles** (the 6,561 from run 11 labelled; LLM today
1,632 calls / 11,783 titles). Active **11,986**. But the description backfill got **0** budget (new jobs used all 600)
and jobs without a description grew 3,151 → 3,545. Fixed: a third of the detail budget is reserved for the backfill
(test added). Laptop back on power ~13:45 (PowerOnline True, 61 %). Logos so far: 1,340 ok.

**Fly trial, 2026-12-18 (paused).** Deployed `dataijob` (website) and `dataijob-api` with remote builds (both
answered: site 500 = no data, API /healthz 200). Self-run `postgres:17` app `dataijob-db` (Managed Postgres $4 plan
not offered by flyctl v0.5.10). First restore streamed through `fly proxy` for ~40 min and Postgres was **OOM-killed
at 256 MB** (kernel log 15:51:15: "Out of memory: Killed process … postgres"; restore "errors ignored: 41") → machine
scaled to 512 MB, database recreated empty. Uploading the dump to the machine failed twice ("connection lost" after
5 MB; this connection uploads ~9 KB/s; today's dump is 33 MB, not 5 MB). Chunked upload started, then the user said
"pause"; everything stopped.

**11.5 re-measured on the real host (Fly, 2026-12-18 ~20:20 UTC).** Google PageSpeed Insights API without a key →
HTTP 429 "Quota exceeded … Queries per day" (shared anonymous quota), so local Lighthouse 13.9.0 (mobile, CPU ×4)
against https://dataijob.fly.dev: home perf 84 / a11y 100 / seo 66; `/data-engineer-jobs` 83 / 100 / 58; a job page
82 / 100 / 61. TTFB 370–550 ms, LCP 1.2–1.5 s, TBT 560–680 ms; benchmarkIndex 860–1,022. SEO is low **by design** on
the trial (NOINDEX=1: robots `Disallow: /` + `noindex`); it was 100 locally without NOINDEX. Performance still < 90
(React hydration under ×4 CPU) → 11.5 stays partial; next lever: fewer client components / smaller first render.
Workable logos (held back while the worker used Workable) started with the worker paused.

### 2026-12-18 evening — logos finished, worker restarted
- Workable logo chunk: 66 board + 6 site icons; second chunk: 33 more. Deferred list now empty.
- Logo table: ok 1,471, none 1,355, error 42 (company careers sites answering 403 after the board redirect; they keep initials).
- Local refresh worker restarted (`docker compose start worker`), 30-minute interval.
- Fly trial still live at https://dataijob.fly.dev with the 14:10 UTC snapshot (12,030 jobs, no refresh on Fly). Awaiting the user's take-down or keep decision.
- Fly trial taken down at the user's request: apps dataijob, dataijob-api, dataijob-db destroyed (volume went with the app); `fly apps list` shows none. Config files (fly.toml, fly.db.toml, frontend/fly.toml) kept in the repo for a later redeploy. Next session: the user will describe website adjustments.

### 2026-12-19 — free-model test (OpenRouter), user request
- Added `OpenRouterClient` + `classify_nostore` (llm.py) and `--provider openrouter --model` (eval_golden.py): rules -> model with NO cache, NO ledger, NO database, so Claude's cached answers can't leak into the comparison. Key copied from job_search/.env (read only, never printed; .env is git-ignored).
- Same settings as accepted 4.3c (golden_v2, prompt 3, full descriptions; 117 ambiguous jobs in 30 calls).
- openai/gpt-oss-120b:free: no longer free (HTTP 404). z-ai/glm-5.3:free, gemma-4-31b/26b, intellect-4: HTTP 429 (free models overloaded; the key itself is not limited).
- nvidia/nemotron-3.5-super-vl:free: 10 of 30 calls before 429; 1 call cut off (finish=length). On the 36 jobs it answered: 33/36 right vs Claude Haiku 30/36 on the same 36. Sample too small to rank; reliability (429s) is the blocker, not accuracy. Results: data/eval_or_*.json.
- Docker engine hung today (docker version times out), so DB-backed tests in test_classify_llm.py could not run; Claude path unchanged.

### 2026-12-20 — Day 13 (OpenRouter first, Claude backup)
- 13.1 built: `LLM_CHAIN` / `OR_DAILY_CAP` (config), `Provider` + `build_chain` + chain loop in `classify_jobs` (llm.py). Falls through on error / 429 (3 tries, 5 s + 10 s) / unparseable / finish=length; a provider failing 3 batches in a row is skipped for the rest of that call; answers cached and ledgered under the model that gave them; all providers capped -> CapReached as before. Chain unset = Claude only (current behaviour; .env not changed). 7 new tests in test_classify_llm.py: NOT RUN yet — Docker engine hung (`docker version` times out), DB tests can't start.
- 13.2 golden v2 (prompt 3, full descriptions, 117 ambiguous). Bar: precision >= 90.7 %, role >= 87.5 %, 0 unlabelled. Claude Haiku (4.3c): 92.7 / 89.5 / 0.
  | model | price in/out per 1M | precision | role | recall | unlabelled |
  |---|---|---|---|---|---|
  | openai/gpt-oss-120b | 0.037 / 0.17 | 86.4 | 81.6 | 90.5 | 16 (2 unparseable calls) |
  | z-ai/glm-5.3-flash | 0.042 / 0.184 | 88.9 | 86.3 | 95.2 | 1 |
  | nvidia/nemotron-3-super-120b-a12b | 0.075 / 0.40 | 82.2 | 84.3 | 98.8 | 0 |
  | nvidia/nemotron-3.5-super-vl:free | 0 | 93.6* | 88.6* | — | 89 (429 after 9 calls) |
  *partial, not a pass. Paid nemotron-3.5-super-vl is 0.15 / 0.47 = no cheaper than Haiku (0.10 / 0.50).
- 13.2 FAILED: no OpenRouter model passes the bar on the full set. Chain not switched on; decision passed to the user. Eval spend on OpenRouter: $0.043.
- User chose option A (2026-12-20): `.env` now has LLM_CHAIN=openrouter:nvidia/nemotron-3.5-super-vl:free,anthropic:claude-haiku-5-5 and OR_DAILY_CAP=1000; build_chain() confirmed it reads both. .env.example documents the settings. Still to do once Docker is back: run test_classify_llm.py (incl. the 7 chain tests), restart the worker, then 13.3 (calls per provider from llm_usage after one run).

### 2026-12-20 — Day 14 code (checks wait for Docker)
- 14.1: detail budget split half/half (was a third for backfill): `_details` in collect.py. Test updated (new 3 / backfill 3 of 6).
- 14.2: live check 2026-12-20, 14 Greenhouse boards: 12 already link to Greenhouse's own job page (form present, 0 redirects); company-hosted boards (Agility Robotics, D2L) link to the company page, and Greenhouse's own job URL redirects there too. Greenhouse's embed form `job-boards.greenhouse.io/embed/job_app?for=<slug>&token=<id>` answered 200, 0 redirects, form present on 5 boards incl. Stripe and Databricks. So `greenhouse.apply_link()`: keep a greenhouse.io link, else the embed form. Store: a known job now takes the source's new apply link (only when the source gives one, so SmartRecruiters detail links are not overwritten). Backfill now also saves the detail's apply link. Lever/Ashby/Workable/Recruitee already store the source's apply URL.
- 14.3: job page already shows the full text and only falls back to "Read the full posting" without text; Playwright test added (no detour link + exactly one Apply link = the API's apply_url).
- New: `scripts/check_apply_links.py` (10 jobs per ATS, follows redirects, PASS at >= 90 % direct).
- Ran: test_ats greenhouse 4 passed; frontend tsc clean. NOT run (need DB): test_pipeline (3 changed/new), test_classify_llm (7 new), Playwright, check_apply_links, missing-description count.
