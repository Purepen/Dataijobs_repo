# Guardrails

Dataijob publishes job postings to the public and asks Google to index them. A confident mistake here is not a
failing test — it is a stranger applying to a job that closed weeks ago, a salary that was never offered, a "Remote
worldwide" role that only hires in the US, or a company listed under someone else's board. Each erodes the one thing
a job site sells: that the listing is real. Search engines also penalise sites whose structured data lies. Read this
before every working session.

## 1. The cardinal rules

1. Never invent a value that exists somewhere. Read the file, call the endpoint, quote the docs.
2. Never invent a value that does not exist yet. Empty fails loudly; plausible fails silently.
3. Never report a result you did not observe.
4. Never weaken a test to make it green — and never edit the golden set to match the classifier.
5. Never claim an operation happened without evidence (a command and its output).
6. Never modify `c:\My files\Case_studies\job_search`. It is the user's live personal tool.

## 2. What could get fabricated here, specifically

| Risk | Where | Why it is tempting |
|---|---|---|
| ATS field names (`first_published`, `publishedAt`, `createdAt`, `releasedDate`) | 2.1–2.5 | Typed from memory they look right; `probe_sources.py` itself marks SmartRecruiters `releasedDate` "unverified live". Capture a fixture. |
| A description endpoint for Workable / a public Teamtailor feed | 2.3, 2.4 | One plausible URL away. Finding 5 and 9 show neither is verified. |
| Golden-set labels | 3.5 | Pre-filling and "reviewing" them yourself is one step; it makes D15 meaningless. Only `reviewed_by=user` counts. |
| Claude model id and API parameters | 4.1 | Memory is stale; the claude-api skill is the source. |
| Salary from prose ("competitive, up to 150k") | 2.5, 11.1 | Looks like a feature; D9 forbids it. |
| Country from a guess ("Remote" → worldwide; "Paris" → France without checking Paris, Texas) | 3.3 | Fills a column; misleads visitors and Google. |
| Aggregator terms ("seems fine for commercial use") | 8.1 | Reading terms is tedious; a summary with no quote is a guess. |
| Company count ("~3,000 companies") | 6.x, 7.x | D16 is an aim. Report `SELECT count(*)`, whatever it is. |
| `datePosted`, `validThrough`, `hiringOrganization.logo` in JSON-LD | 11.2 | Schema "requires" them; filling with first_seen/guesses is easy. Omit what we don't have. |
| Next.js / library versions | 10.1 | Read with `npm view`, pin exactly. |
| Contrast ratios ("passes AA") | 10.3, 11.6 | Eyeballing is faster; unvibe rule 7 requires them computed. Only the script's output counts. |
| "Unvibe audit passed" | 11.6 | A checklist ticked from memory. Each tick needs a grep result, a ratio or a screenshot. |
| `SITE_URL`, bot contact URL | 1.2, D17 | A realistic `https://dataijob.com` placeholder would go live in sitemaps and JSON-LD. Leave empty; code refuses to build the sitemap without it. |

## 3. What "done" means

Before a stage is marked complete, the PROGRESS entry answers:

1. What was run — the literal command.
2. What it output — the literal result, including counts.
3. What was looked up, and where (URL, file path, fixture name).
4. What was decided rather than looked up, and why that was legitimate (reference a D-number if it exists).
5. What is still unverified.

## 4. The time-bomb register

### 4.1 Mass expiry from an empty 200
**Detonates:** the first run after Greenhouse/SmartRecruiters returns 200 + no jobs for a live company (outage, slug change). Every job of that company vanishes from the site and from Google.
**Defuse:** D12 + 5.4 — a source that had jobs and now returns zero counts as a failed fetch; tested with a real empty fixture.

### 4.2 Old backlog floods "newest"
**Detonates:** the day Day 6/7 adds hundreds of companies; their year-old jobs without `posted_at` get `first_seen = today` and bury genuinely new jobs.
**Defuse:** D7 — first-fetch undated jobs get `listed_at = NULL`, sorted last (`NULLS LAST` in every query; 1.5 Watch).

### 4.3 Re-published dates
**Detonates:** Ashby and others move a job's date forward on re-publish; a weeks-old job jumps to the top every few days.
**Defuse:** `listed_at` never later than `first_seen` (5.3), as job_search already learned.

### 4.4 Wrong-company boards
**Detonates:** at registry scale, a slug like `atlas` or `nova` matches a different company's board; the site lists their jobs under the wrong brand.
**Defuse:** 6.3 identity check; the 5 known wrong matches from job_search are a permanent regression test.

### 4.5 Personal data in a public product
**Detonates:** first public deploy. The job_search User-Agent carries the user's portfolio URL; its `.env` carries personal keys; its config carries CV and Lagos preferences.
**Defuse:** 1.2 and 1.3 Checks grep for them; nothing from `job_search/.env` or `data/` is copied.

### 4.6 A secret already exposed
**Detonates:** whenever someone uses the key printed on 2026-12-15 from the malformed `Dataijob/.env`.
**Defuse:** user rotates it before Day 4; the new key lives only in `.env`, never in a log line or PROGRESS.

### 4.7 Frozen website
**Detonates:** after the first deploy, when the site shows the build-day jobs forever and "updates every 6 hours" is false.
**Defuse:** 10.3 Check observes a new job appearing without a rebuild.

### 4.8 Mock more forgiving than the API
**Detonates:** live ingestion, when epoch-ms dates (Lever), RFC 822 dates (RSS), `null` locations, or HTML entities hit code tested on hand-written dicts.
**Defuse:** fixtures are captured responses (2.2); `dates.parse` keeps its job_search tests.

### 4.9 LLM cost runaway
**Detonates:** the first full-registry run, when tens of thousands of titles go to the API because rules were loose or the cache key misses on punctuation.
**Defuse:** rules first, cache second (4.2 Check: second pass = 0 calls), `LLM_DAILY_CAP` from the 4.4 estimate, per-call token ceiling.

### 4.10 Affiliate links "cleaned"
**Detonates:** silently, forever: Careerjet/Jooble clicks earn nothing.
**Defuse:** 12.4 stores and renders the API's URL byte-for-byte; a test compares them.

### 4.11 Silently carried failure
**Detonates:** a week later, when a stage that "mostly worked" (e.g. 7.1) is assumed done and later stages build on numbers it never produced.
**Defuse:** a failed stage stops the day and is written as FAILED in PROGRESS; the next day starts by deciding, in writing, whether to retry or descope.

### 4.12 Breaking job_search
**Detonates:** if a "port" edits the original files or its DB, the user's personal radar stops working.
**Defuse:** job_search is read-only to this build; copy, then edit the copy. `git -C job_search status` before and after Day 2 shows no change.

## 5. When blocked

| Situation | Do |
|---|---|
| An endpoint/field can't be verified | Record the URL tried and the status code; use the plan's fallback (snippet policy, drop source). Don't guess. |
| Terms of a source are ambiguous | Mark `deny`, quote the clause, ask the user. |
| Classifier misses D15 | Fix rules/prompt; if still short, report the numbers and ask. Never relabel. |
| A key, domain or repo URL is needed | Stop and ask the user; leave the env var empty meanwhile. |
| A stage's Check fails | Log FAILED with output; stop the day. |
| Unsure whether a location means X | Return unknown. |

## 6. Self-check before writing the log

Phrases that signal assertion, not observation: "should work", "appears to", "as expected", "roughly N jobs"
(not computed), "tests pass" without the command and output, "terms allow it" without a quote.

Domain check: **for every number about jobs or companies in the entry, could I paste the SQL or command that produced it?**

## 7. The single question

> If someone asked me to prove this works, could I — right now, with a command and its output, without saying
> "trust me"?

If not, the stage is not done.
