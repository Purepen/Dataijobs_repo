# Reviewing the golden set

`golden_titles.csv` holds 300 real job titles from your old job_search database. Your labels become the answer key
that the job classifier is measured against (it must reach 90 % role accuracy and 95 % precision on "is this a
data/AI job?"). Nobody, including Claude, may change your labels later to make the classifier look better.

## What to do, row by row

Open the file in Excel. Edit only these columns:

| Column | What to put |
|---|---|
| `is_data_ai` | `yes` or `no`: would this job belong on Dataijob? |
| `role` | if `yes`, one key from the table below; if `no`, leave empty |
| `seniority` | one key from the seniority table (pre-filled by the rules; correct it if wrong) |
| `reviewed_by` | type `user` when you've checked the row |
| `notes` | optional: anything unsure |

- **120 rows have `is_data_ai` and `role` empty on purpose.** The rules could not decide them, and these are what
  Claude will judge. Fill them yourself, without guessing what Claude would say.
- The other 180 rows are pre-filled from the rules. Confirm or correct them; don't assume they are right.
- Leave `id`, `title` and the three `rules_*` columns unchanged.
- Save as **CSV UTF-8** (Excel: File → Save As → "CSV UTF-8 (Comma delimited)").

## Role keys

| Key | Role |
|---|---|
| `data_analyst` | Data Analyst |
| `bi_analytics_engineer` | BI / Analytics Engineer |
| `data_scientist` | Data Scientist |
| `data_engineer` | Data Engineer |
| `ml_engineer` | ML Engineer |
| `ai_llm_engineer` | AI / LLM Engineer |
| `mlops_ml_platform` | MLOps / ML Platform |
| `research_scientist` | Research Scientist |
| `data_ai_product_manager` | Data / AI Product Manager |
| `data_ai_leadership` | Data / AI Leadership (Head / Director / VP) |

## Seniority keys

`intern`, `junior`, `mid`, `senior`, `lead_plus` (lead, staff, principal, head, director, VP, people manager),
`unknown` (the title doesn't say).

## Scope reminders (decided 2026-12-15)

The taxonomy is the core one: data annotation, AI trainer / rater, data entry, sales engineers and marketing roles are
`no`, even when the title mentions AI or data.
