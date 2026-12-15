-- A job can sit in several regions ("London | New York"; "Remote: EMEA, LATAM, Canada, USA"), and the region filter
-- must match any of them (PLAN 3.3, decided 2026-12-15). Replaces the single `region` column; no data existed yet.
ALTER TABLE jobs DROP COLUMN region;
ALTER TABLE jobs ADD COLUMN regions text[] NOT NULL DEFAULT '{}';   -- taxonomy.REGIONS keys; empty = unknown
CREATE INDEX jobs_regions ON jobs USING gin (regions);
