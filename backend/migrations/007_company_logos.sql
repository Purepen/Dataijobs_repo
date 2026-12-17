-- PLAN 11.7: company logos, fetched once from the company's own board (or website icon) and served from our host.
CREATE TABLE company_logos (
    company_id   bigint PRIMARY KEY REFERENCES companies(id) ON DELETE CASCADE,
    status       text NOT NULL CHECK (status IN ('ok', 'none', 'error')),  -- none = no logo found; error = retry later
    source       text CHECK (source IN ('board', 'site_icon')),
    source_url   text,
    content_type text,                       -- always image/png after resizing
    image        bytea,                      -- <= 128 x 128 px PNG
    width        integer,
    height       integer,
    error        text,
    fetched_at   timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT ON company_logos TO dataijob_read;
