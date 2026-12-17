# Dataijob design spec

Design authority: the unvibe skill (D19). Order: the user's brief ("very professional, updates itself, newest on top")
> unvibe's 11 house rules > its principles > its finish defaults.

## 1. Quality in one line

**Reads like a well-kept departures board: on a phone you can scan fifty jobs in a minute, and every line you see is
live, dated and goes straight to the company.**

Trade-offs are settled by that line: density and honesty beat decoration. If a choice makes a row slower to scan or
a date less certain, it loses.

## 2. Who visits and what each page does

Visitors are job seekers in data and AI, scanning many listings, often on a phone, often several times a week. They
come from Google (a job or a "remote data engineer jobs" search) or return directly to see what is new.

| Page | Its one job |
|---|---|
| Home `/` | **Is** the job list: newest first, filters, "Updated N min ago". No hero, no marketing. |
| Landing pages (`/data-engineer-jobs`, `/remote-ml-engineer-jobs` …) | The same list, pre-filtered, with a title that names the place. |
| Job `/jobs/[id]-[slug]` | Decide whether to apply: what, who, where, pay if stated, the description, one Apply action. |
| Closed job | Say plainly that it closed and when; show similar open jobs. Never a dead end. |
| 404 | Say the page does not exist; offer the list and a search box. |
| About / bot `/about` | Where the jobs come from, how often they refresh, how to contact us. |

Cut on purpose: accounts, saved jobs, email alerts, company profiles, blog, pricing, testimonials, "trusted by" logos.
They can come later; none helps a first visitor find a live job today.

## 3. The look, from the subject

A **dense, trustworthy listings index**, not a marketing site. References: a station departures board, a newspaper's
classified columns, a well-set timetable.

- **Rows, not cards.** Each job is one row in a table-like list: title (the anchor), company, place and work mode,
  pay when stated, age. Metadata sits in fixed columns on wide screens and in one line of running text on phones
  ("Acme AI, Berlin, hybrid. €90k–110k a year."), never in chips joined by middots (rule 1).
- **Lines that do a job.** Hairlines between rows are allowed because this *is* a ledger (rule 5); no lines between
  page sections.
- **Square-ish shape.** Radii 4 px (fields, buttons), 8 px (panels), full pill only for the filter toggle on phones.
- **Grid.** Wide screens: a narrow filter column on the left, the list beside it, page width ≤ 1440 px. Phones: one
  column, filters in a sheet opened by a "Filters (2)" button, 16 px gutters.
- **Motion.** Almost none: 150–200 ms colour and opacity on hover/press, the filter sheet slides 16 px. Nothing
  loops; reduced motion removes the slide.
- **Brand mark.** The word "Dataijob" set in the mono face; no logo glyph, no AI sparkle.

## 4. The one in-text highlight idea (rule 3)

**Fresh ink.** A job's age is printed like a timestamp on a board ("2 h", "5 d") in the mono face. Jobs that are new
since the visitor's last visit (stored in their own browser, nothing sent to us) get their timestamp in the accent
ink with a thin underline drawn like a stamp's baseline, and nothing else changes. No "NEW" badge, no pulsing dot
(rule 9). This is the only place the highlight appears.

## 5. Fonts (2 families)

| Face | Use | Why |
|---|---|---|
| **Atkinson Hyperlegible Next** | Everything people read: titles, body, controls | Drawn for legibility (distinct I/l/1, O/0), so long job titles and company names scan fast on a phone; it has character without being a stock grotesque. |
| **IBM Plex Mono** | Timestamps, salaries, the wordmark, counts | Digits line up by nature (ledger columns), and it gives the "board" voice to the one highlight idea. |

Both are self-hosted from `@fontsource` (OFL), `font-display: swap`, Atkinson's regular and bold preloaded. Two weights
per screen (400 and 700). Neither is on rule 6's banned list.

## 6. Cool palette (rule 7), named by job

| Token | Light | Dark |
|---|---|---|
| `--bg` | `#f4f7f9` cool paper | `#0e161c` |
| `--surface` | `#ffffff` | `#17222a` (raised = lighter) |
| `--text` | `#14212b` ink | `#e6edf1` |
| `--text-muted` | `#4d5d69` | `#9fb0bb` |
| `--line` | `#c9d3da` row hairlines only | `#33434e` |
| `--accent` | `#0a6b72` deep teal | `#5cc3c9` |
| `--danger` | `#b42318` | `#ff8a80` |

Contrast, computed (WCAG 2.2, node, 2026-12-17): text 15.22 / 16.38 (light bg / surface), 15.43 / 13.67 (dark);
muted 6.33 / 6.81, 8.17 / 7.24; accent 5.81 / 6.25, 8.78 / 7.78; danger 6.11 / 6.57, 8.00 / 7.08. All ≥ 4.5:1.
`--line` (1.41 light, 1.79 dark) separates rows only and never carries meaning; form-field borders and focus rings
get a separate `--line-strong` token chosen in 10.3 to reach ≥ 3:1. The 10.3 script recomputes every pair.

**Accent budget (rule 11):** the Apply button, the fresh-ink timestamps, and the focus ring. Links, headings, icons
and filter labels stay neutral.
