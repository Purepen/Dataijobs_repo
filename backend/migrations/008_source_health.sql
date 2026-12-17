-- PLAN 12.2 source health. A company whose board fails 5 runs in a row moves to the watchlist (reason 'failures'),
-- its listed jobs are closed as 'source_unreachable' (they can no longer be verified as open), and it is retried once
-- a day; when it answers again it is active again and its still-posted jobs reopen.
ALTER TABLE companies ADD COLUMN watchlist_reason text;          -- 'failures' = moved by source health
ALTER TABLE companies ADD COLUMN last_attempt_at timestamptz;    -- every fetch attempt, ok or not
ALTER TABLE jobs ADD COLUMN expired_reason text;                 -- 'source_unreachable' | NULL (gone from the board)

CREATE VIEW source_health AS
SELECT 'company' AS kind, ats || ':' || slug AS source, name, status, watchlist_reason, consecutive_failures,
       last_ok_at, last_attempt_at, last_job_count
  FROM companies WHERE status = 'active' OR watchlist_reason = 'failures'
UNION ALL
SELECT 'aggregator', key, key, CASE WHEN enabled THEN 'active' ELSE 'disabled' END, NULL, consecutive_failures,
       last_ok_at, NULL, last_job_count
  FROM sources;
GRANT SELECT ON source_health TO dataijob_read;
