-- Company discovery state (PLAN 6.1–6.4): one row per candidate, written as each probe finishes, so an
-- interrupted run resumes where it stopped.
CREATE TABLE discovery_state (
    key              text PRIMARY KEY,            -- '<source>:<id>' e.g. 'yc:circuithub', 'seed:Databricks'
    source           text NOT NULL,               -- seed | yc | common_crawl | list:<name>
    name             text NOT NULL,
    domain           text,                        -- registrable domain from the candidate's website, if known
    status           text NOT NULL CHECK (status IN ('found', 'empty', 'not_found', 'error')),
    ats              text,
    slug             text,
    board_name       text,                        -- the board's own display name, when the ATS exposes one
    jobs_total       integer,
    data_ai_yes      integer,                     -- titles the rules call data/AI
    data_ai_ambiguous integer,
    identity         text CHECK (identity IN ('accepted', 'rejected', 'needs_review')),
    identity_reason  text,
    meta             jsonb NOT NULL DEFAULT '{}', -- e.g. YC tags, team size
    error            text,
    probed_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX discovery_state_source ON discovery_state (source, status);
