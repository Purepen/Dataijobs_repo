# Reviewing golden set v2

`golden_v2.csv` holds 180 real job postings fetched live on 2026-12-16 from 98 companies. It is the **final test** for
Claude's job sorting (stage 4.3c): one run, against the same bar as before (95 % precision on "is this a data/AI
job?", 90 % correct role). None of these titles was used to develop the classifier.

## What's different from the first review

- **Every row is blank.** Nothing is pre-filled except seniority, so nothing nudges your answer.
- **Each row has a description excerpt**: exactly the first ~1,000 characters the classifier sees. Excerpts often
  start with "About the company" text. If the excerpt doesn't tell you what the job is, open `url` and judge from the
  real posting; your label should be the truth, not a guess from the excerpt.
- **Please label it yourself.** If any AI tool helps you, say which one in the `notes` of row 1. If it is Claude, the
  test would grade Claude against Claude and its result would not count.

## Columns to edit

| Column | What to put |
|---|---|
| `is_data_ai` | `yes` or `no`: would this job belong on Dataijob? |
| `role` | if `yes`, one key from the table below; if `no`, leave empty |
| `seniority` | pre-filled by the rules; correct it if wrong |
| `reviewed_by` | type `user` when you've checked the row |
| `notes` | optional |

Leave `id`, `title`, `company`, `url`, `description_excerpt` and the `rules_*` columns unchanged. Save as
**CSV UTF-8**. Keep the file name `golden_v2.csv`, or tell me the new name.

## Role keys

`data_analyst`, `bi_analytics_engineer`, `data_scientist`, `data_engineer`, `ml_engineer`, `ai_llm_engineer`,
`mlops_ml_platform`, `research_scientist`, `data_ai_product_manager`, `data_ai_leadership`.
(Descriptions of each are in `GOLDEN_REVIEW.md`.)

## Seniority keys

`intern`, `junior`, `mid`, `senior`, `lead_plus`, `unknown`.

## The line you drew last time (for consistency)

Engineers who **build** AI systems (agents, LLM features, AI libraries, ML platforms) count; engineers who work on a
product that merely **uses** AI do not. Managers of data / analytics / AI teams count as `data_ai_leadership`.
Data annotation, AI training/rating, data entry, sales/solutions engineers and marketing roles are `no`.
