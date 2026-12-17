# Aggregator terms review (PLAN 8.1) — read 2026-12-17

Rule (GUARDRAILS / 8.1 Watch): a source is enabled only with a quoted clause that permits showing its jobs on our
site. Unreadable or unclear terms = **deny** until the user decides. Quotes are verbatim from the pages listed (read by
fetch on 2026-12-17; long sentences cut at "[...]").

| Source | Decision | Conditions we must meet |
|---|---|---|
| himalayas | **allow** (attribution) | visible "via Himalayas" credit + link to the Himalayas job; never pass on to other boards / aggregators / Google Jobs (no JobPosting markup, no feeds); cache; remove expired jobs; ≤ 60 req/min (no key) |
| remoteok | **allow** (attribution) | link to the Remote OK job URL **without nofollow** + mention Remote OK as source; no Remote OK logo |
| remotive | **undecided — user** | ambiguous "do not submit to third party websites"; if allowed: link back + mention, ≤ 2 req/min (advised ≤ 4/day), no JobPosting markup, no signup gating |
| 4dayweek | deny | forbids populating a competing job board |
| hn_whos_hiring | deny | YC terms restrict reproduction/publishing (partly read) |
| weworkremotely | deny (unreadable) | 403 on terms and feed pages |
| jobicy | deny (unreadable) | 403 on terms and feed pages |
| workingnomads | deny (unreadable) | 404 on api and terms pages |
| landing_jobs | deny (unreadable) | 404 on api and terms pages |
| arbeitnow | deny (unread) | DNS failure while fetching; retry later |
| arbeitsagentur | deny (unclear) | no terms; README: no official API |
| hotnigerianjobs | deny (unreadable) | terms URL redirects to 404 |
| techcabal_jobs | deny (unreadable) | 403 |
| myjobmag | deny (unclear) | terms have no clause on redistributing listings |

## Himalayas
- https://himalayas.app/docs/remote-jobs-api — "You can show the jobs on your own job board, site or app without asking us first."
- same page — "Do not pass them on to other job boards, aggregators, Google Jobs or LinkedIn Jobs, including through feeds" [...]
- same page — "These obligations apply to commercial and personal integrations" … "The API is free to use."
- same page — "Without an API key it allows 60 requests a minute."
- https://himalayas.app/terms, clause 113 — "You may use the API in personal and commercial integrations, including showing Himalayas jobs on your own job board" [...]
- 113(b) — "Clearly identify Himalayas as the source of the jobs, with a visible link to the Himalayas job or to himalayas.app."
- 113(c) — "Show the jobs only on sites and apps you operate."
- 113(d) — "Cache job data where you can, stay within your request limits, and remove jobs once they expire."
- 113(f) — "Uses that meet these conditions need no further approval from us."

## Remote OK
- https://remoteok.com/api (first JSON element, key "legal") — "API Terms of Service: Please link back (with follow, and without nofollow!) to the URL on Remote OK and mention Remote OK as a source" [...] "If you do not we'll have to suspend API access."
- same — "Please don't use the Remote OK logo without written permission as it's a registered trademark" [...]
- https://remoteok.com/legal — "You agree to link back with a web hyperlink or in-app hyperlink to our site on the page or app screen" [...]

## Remotive (undecided)
- https://github.com/remotive-com/remote-jobs-api — "Please do not submit Remotive jobs to third Party websites, including but not limited to: Jooble, Neuvoo, Google Jobs" [...]
- same — "Please link back to the URL found on Remotive AND mention Remotive as a source" [...] "If you don't do that, we'll terminate your API access, sorry!"
- same — "Displaying our jobs in order to collect signups/email addresses to show a listing constitutes a breach" [...]
- same — "Note that excessive requests (more than 2x per minute) will be blocked." "we advise max. 4 times a day". "Jobs displayed are delayed by 24 hours".
- same — "We offer a private, paid-for API, please email us at hello(at)remotive(dot)com for more information."

## 4 Day Week
- https://4dayweek.io/terms — "(d) do not use the Results to build, train or populate a competing job board"
- same — "(a) credit 4dayweek.io as the source and, wherever your medium allows a link, link to the page we return for that job"

## Hacker News (Algolia)
- https://hn.algolia.com/api — page contained only a title. https://www.ycombinator.com/legal — the verbatim part had no API clause; the
  unread remainder (summarised, unverified) restricts displaying/reproducing content and scraping. Deny.

## Unreadable / unclear
- weworkremotely, jobicy, techcabal: HTTP 403 on the terms pages. workingnomads, landing.jobs: HTTP 404. hotnigerianjobs:
  terms.php → 302 → 404.php. arbeitnow: DNS failure during fetch. arbeitsagentur: https://github.com/bundesAPI/jobsuche-api
  README — "bietet die Bundesagentur für Arbeit dafür bis heute keine offizielle API an." myjobmag: https://www.myjobmag.com/terms —
  only "You have the right to redistribute the service (alerts) we send to you." (alerts, not listings).
