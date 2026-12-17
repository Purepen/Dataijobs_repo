-- Aggregators (PLAN 8.1–8.2). Decisions and quotes: backend/data/aggregator_terms.md (reviewed 2026-12-17).
ALTER TABLE sources ADD COLUMN terms_decision text CHECK (terms_decision IN ('allow', 'deny', 'undecided'));
ALTER TABLE sources ADD COLUMN link_follow boolean NOT NULL DEFAULT false;   -- Remote OK: link back "without nofollow"
ALTER TABLE jobs ADD COLUMN expires_at timestamptz;                           -- source-published expiry (Himalayas)

INSERT INTO sources (key, kind, content_policy, enabled, terms_url, attribution, terms_decision, link_follow) VALUES
  ('himalayas',      'aggregator', 'snippet', true,  'https://himalayas.app/terms',                       'via Himalayas', 'allow',     false),
  ('remoteok',       'aggregator', 'snippet', true,  'https://remoteok.com/api',                          'via Remote OK', 'allow',     true),
  ('remotive',       'aggregator', 'snippet', false, 'https://github.com/remotive-com/remote-jobs-api',   'via Remotive',  'undecided', false),
  ('4dayweek',       'aggregator', 'snippet', false, 'https://4dayweek.io/terms',                         NULL, 'deny', false),
  ('hn_whos_hiring', 'aggregator', 'snippet', false, 'https://www.ycombinator.com/legal',                 NULL, 'deny', false),
  ('weworkremotely', 'aggregator', 'snippet', false, 'https://weworkremotely.com/terms-of-service',       NULL, 'deny', false),
  ('jobicy',         'aggregator', 'snippet', false, 'https://jobicy.com/terms',                          NULL, 'deny', false),
  ('workingnomads',  'aggregator', 'snippet', false, NULL,                                                NULL, 'deny', false),
  ('landing_jobs',   'aggregator', 'snippet', false, NULL,                                                NULL, 'deny', false),
  ('arbeitnow',      'aggregator', 'snippet', false, 'https://www.arbeitnow.com/terms',                   NULL, 'deny', false),
  ('arbeitsagentur', 'aggregator', 'snippet', false, 'https://github.com/bundesAPI/jobsuche-api',         NULL, 'deny', false),
  ('hotnigerianjobs','aggregator', 'snippet', false, NULL,                                                NULL, 'deny', false),
  ('techcabal_jobs', 'aggregator', 'snippet', false, NULL,                                                NULL, 'deny', false),
  ('myjobmag',       'aggregator', 'snippet', false, 'https://www.myjobmag.com/terms',                    NULL, 'deny', false)
ON CONFLICT (key) DO NOTHING;
