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

Day 3 complete (all 5 stages). Next: **4.1 API client** (first paid Claude API calls).

Waiting on the user:
- Rotate the `toapi` (ToAPIs) key at the provider and replace it in `.env` — the value there is still the one printed on 2026-12-15 (checked by substring match, value not printed).
- Repo `https://github.com/Purepen/Dataijobs_repo.git` added as `origin`, **not pushed**. User asked (2026-12-15) to make it private; Claude cannot (no `gh`, no token). Re-checked at end of Day 3: page still returns HTTP 200 without login = still public. Push only after it returns 404.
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
