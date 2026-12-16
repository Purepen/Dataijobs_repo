-- Daily ledger of LLM calls (PLAN 4.1): enforces LLM_DAILY_CAP and feeds the 4.4 cost estimate.
CREATE TABLE llm_usage (
    day             date    NOT NULL,          -- UTC
    model           text    NOT NULL,
    calls           integer NOT NULL DEFAULT 0,
    input_tokens    bigint  NOT NULL DEFAULT 0,
    output_tokens   bigint  NOT NULL DEFAULT 0,
    titles          integer NOT NULL DEFAULT 0,
    rejected        integer NOT NULL DEFAULT 0, -- answers dropped by validation (missing id, out-of-enum)
    PRIMARY KEY (day, model)
);
