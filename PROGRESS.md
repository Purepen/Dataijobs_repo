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

Planning complete (2026-12-15). No stage started. Next: **1.1 Repository**.

Waiting on the user:
- Rotate the API key from the malformed `Dataijob/.env` (printed in the planning session) — before Day 4.
- Create the private GitHub repo `dataijob` and share its URL (1.1); `gh` is not installed here.
- `ANTHROPIC_API_KEY` for Day 4.
- Review the golden set at 3.5.
- Adzuna / Careerjet / Jooble keys for 12.4 (optional; skipped if absent).

## Planning — 2026-12-15

Findings verified by command before writing the plan (details in PLAN.md "Findings"): job_search registry = 373
companies (not 575); Claude judge uses the personal CLI subscription; Workable list API has no descriptions;
Ashby compensation present on 907/907 OpenAI jobs; Greenhouse has no structured salary; Common Crawl CDX returned
504 three times; yc-oss list = 6,417 companies; Teamtailor guessed endpoint 404; `gh` not installed.

Unverified: Common Crawl Parquet access, any Teamtailor or Workable-detail endpoint, aggregator terms, Haiku model id.

## Day 1 — Foundation

_Not started._
