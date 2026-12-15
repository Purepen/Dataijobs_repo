-- Dataijob schema v1 (PLAN stage 1.5).
-- role / seniority / region are plain text: their allowed values live in one place, dataijob/taxonomy.py (stage 3.1),
-- and are validated in code. Small fixed vocabularies that never change with the taxonomy get CHECK constraints here.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE companies (
    id                    bigserial PRIMARY KEY,
    name                  text NOT NULL,
    ats                   text,                      -- greenhouse | ashby | lever | lever_eu | workable | ...
    slug                  text,
    website               text,
    regions               text[] NOT NULL DEFAULT '{}',
    status                text NOT NULL DEFAULT 'active'
                          CHECK (status IN ('active', 'watchlist', 'needs_review', 'excluded')),
    discovered_via        text,                      -- job_search_seed | yc | common_crawl | list:<url> | aggregator
    first_fetched_at      timestamptz,               -- NULL = never fetched; drives D7 (first-fetch jobs get listed_at NULL)
    last_ok_at            timestamptz,
    last_job_count        integer,                   -- D12: a drop from >0 to 0 counts as a failed fetch
    consecutive_failures  integer NOT NULL DEFAULT 0,
    created_at            timestamptz NOT NULL DEFAULT now(),
    UNIQUE (ats, slug)
);
CREATE INDEX companies_name_trgm ON companies USING gin (name gin_trgm_ops);

CREATE TABLE sources (                               -- aggregators (company ATS feeds live in companies)
    key                   text PRIMARY KEY,          -- remotive | arbeitnow | adzuna | ...
    kind                  text NOT NULL CHECK (kind IN ('aggregator')),
    content_policy        text NOT NULL CHECK (content_policy IN ('full', 'snippet')),
    enabled               boolean NOT NULL DEFAULT false,   -- only true after the stage 8.1 terms review
    terms_url             text,
    attribution           text,
    first_fetched_at      timestamptz,
    last_ok_at            timestamptz,
    last_job_count        integer,
    consecutive_failures  integer NOT NULL DEFAULT 0
);

CREATE TABLE jobs (
    id                bigserial PRIMARY KEY,
    source            text NOT NULL,                 -- '<ats>:<slug>' for company feeds, aggregator key otherwise
    external_url      text NOT NULL UNIQUE,          -- the posting's own URL at the source
    apply_url         text,                          -- stored byte-for-byte (affiliate links, GUARDRAILS 4.10)
    company_id        bigint REFERENCES companies(id),
    company_name      text NOT NULL DEFAULT '',      -- aggregator jobs have a name but no registry row
    title             text NOT NULL,
    description       text,                          -- sanitised HTML (full) or plain snippet (snippet)
    content_policy    text NOT NULL CHECK (content_policy IN ('full', 'snippet')),
    location_raw      text,
    countries         text[] NOT NULL DEFAULT '{}',  -- ISO 3166-1 alpha-2; empty = unknown (D14)
    region            text,                          -- NULL = unknown
    remote_type       text NOT NULL DEFAULT 'unknown'
                      CHECK (remote_type IN ('remote', 'hybrid', 'onsite', 'unknown')),
    salary_min        numeric,                       -- D9: structured source fields only
    salary_max        numeric,
    salary_currency   char(3),
    salary_period     text CHECK (salary_period IN ('hour', 'day', 'week', 'month', 'year')),
    role              text,                          -- taxonomy.py
    seniority         text,                          -- taxonomy.py
    classified_by     text CHECK (classified_by IN ('rules', 'cache', 'llm')),
    posted_at         timestamptz,                   -- from the source; NULL when it sends none
    first_seen        timestamptz NOT NULL DEFAULT now(),
    last_seen         timestamptz NOT NULL DEFAULT now(),
    listed_at         timestamptz,                   -- D7 sort key; NULL sorts LAST (never rely on the default)
    missed_fetches    integer NOT NULL DEFAULT 0,    -- D12
    status            text NOT NULL DEFAULT 'active'
                      CHECK (status IN ('active', 'expired', 'duplicate')),
    expired_at        timestamptz,
    dup_of            bigint REFERENCES jobs(id),
    group_key         text,                          -- sha1(company|title), ported from job_search dupes.py
    search            tsvector GENERATED ALWAYS AS (
                          setweight(to_tsvector('simple', coalesce(title, '')), 'A') ||
                          setweight(to_tsvector('simple', coalesce(company_name, '')), 'B') ||
                          setweight(to_tsvector('simple', left(coalesce(description, ''), 20000)), 'C')
                      ) STORED,
    CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max)
);
-- The listing query: active jobs, newest first, undated-first-fetch jobs last (PLAN 1.5 Watch).
CREATE INDEX jobs_listing ON jobs (status, listed_at DESC NULLS LAST, id DESC);
CREATE INDEX jobs_search ON jobs USING gin (search);
CREATE INDEX jobs_company_trgm ON jobs USING gin (company_name gin_trgm_ops);
CREATE INDEX jobs_group ON jobs (group_key) WHERE status = 'active';
CREATE INDEX jobs_source ON jobs (source);
CREATE INDEX jobs_role ON jobs (role) WHERE status = 'active';
CREATE INDEX jobs_countries ON jobs USING gin (countries);

CREATE TABLE runs (
    id          bigserial PRIMARY KEY,
    trigger     text NOT NULL CHECK (trigger IN ('scheduled', 'manual')),
    started     timestamptz NOT NULL DEFAULT now(),
    finished    timestamptz,                         -- NULL = the process stopped mid-run
    counts      jsonb NOT NULL DEFAULT '{}',         -- per-source fetched / stored / duplicates / expired / failed
    error       text
);

CREATE TABLE llm_cache (
    title_norm  text PRIMARY KEY,                    -- lowercase, punctuation collapsed (stage 4.2)
    is_data_ai  boolean NOT NULL,
    role        text,
    seniority   text,
    model       text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
