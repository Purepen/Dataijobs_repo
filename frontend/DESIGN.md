# Dataijob design spec

**Approved by the user 2026-12-17** after two samples. Their brief (overrides the house rules where they conflict):
"each filter … of different pages for selection, i will like to add more pages … each job should be designed and have
its own borders … make it more aesthetic and colourful as best practices … though i love the colour", with two
reference screenshots (a Nigerian job board: bordered job cards with logo, "Title at Company", summary, date and tag;
hotnigerianjobs.com: a row of browse tabs — Today, Yesterday, By field, By role, By state …). Then: "yes go ahead with
this and build it carefully". Sections 3–4 and 6 below are revised to that brief; rules it does not touch still apply.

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

- **Browse tabs (user brief).** A dark teal band carries the wordmark, "N open roles, updated N min ago" and tabs
  that are real pages: Latest jobs, Today, This week, By role, By region, By country, Remote, Companies. The current
  tab is marked (`aria-current`). Every filter combination is a URL that can be shared and crawled.
- **One bordered card per job (user brief).** Card: initials badge (no logos exist; tinted by job family), title as
  the anchor, "at Company", a two-line summary taken from the role's own section, then a facts line: date (calendar
  icon), place (pin icon), pay when stated (mono), work mode, role tag. Facts are separated by space and icons, never
  by middots (rule 1). The whole card is one link with a visible focus ring; hover lifts it 1 px.
- **Colour by job family (user brief "colourful").** Five cool families, each a text colour on its own tint:
  analytics blue, data engineering teal, science and research green, ML/AI indigo, product and leadership plum.
  Used on the badge, the role tag, the browse dots and tiles; nowhere else.
- **Shape.** Radii 6 px (fields, buttons, tags, badges) and 12 px (cards, panels). Soft shadow only on hover.
- **Grid.** Wide screens: the card list with a 300 px browse column on the right (by role, by region); page width
  ≤ 1240 px. Phones: one column, 16 px gutters, tabs scroll sideways, filters collapse behind "Filters".
- **Motion.** Almost none: 150–200 ms colour and opacity on hover/press, the filter sheet slides 16 px. Nothing
  loops; reduced motion removes the slide.
- **Brand mark.** The word "Dataijob" set in the mono face; no logo glyph, no AI sparkle.

## 4. The one in-text highlight idea (rule 3)

**Fresh ink.** Each card's date sits in its facts line. Jobs that are new since the visitor's last visit (stored in
their own browser, nothing sent to us) get that date in the accent ink, bold, with a thin underline drawn like a
stamp's baseline, and nothing else changes. No "NEW" badge, no pulsing dot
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

Job families (light text on tint / dark text on tint, computed 2026-12-17): analytics `#1d5fa6` on `#e4eef9` 5.52,
`#8cc0f5` on `#16283a` 7.85; engineering `#0a6b72` on `#e0f1f2` 5.37, `#5cc3c9` on `#112c2f` 7.09; science `#2c6e3f`
on `#e2f1e6` 5.27, `#7fcf95` on `#16301e` 7.63; ML/AI `#3f4aa0` on `#e8eaf8` 6.51, `#a9b0f2` on `#1d2142` 7.55;
product `#7a3b78` on `#f4e7f3` 6.45, `#e2a6df` on `#33192f` 8.14. Band: `#0f2a33` with `#e6f2f3` text.

**Accent budget (rule 11):** the primary action (Find jobs, Apply), the fresh-ink dates and
the focus ring. Family colours are the brief's "colourful" layer and stay on badges, tags and tiles.
