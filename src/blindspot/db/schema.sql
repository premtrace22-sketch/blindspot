-- Project Blindspot schema. Idempotent: safe to run on every start.
-- Conventions: timestamps are UTC (TIMESTAMPTZ); money in native currency with ISO code;
-- missing values are NULL with a *_null_reason column where it matters (SPEC §0).

CREATE SEQUENCE IF NOT EXISTS seq_fact_id START 1;
CREATE SEQUENCE IF NOT EXISTS seq_ledger_id START 1;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS companies (
    company_id    VARCHAR PRIMARY KEY,          -- our stable id, e.g. ISIN
    isin          VARCHAR,
    name          VARCHAR NOT NULL,
    region        VARCHAR NOT NULL,             -- US | EU
    country       VARCHAR,                      -- ISO-2 of domicile
    primary_exchange VARCHAR,
    ticker        VARCHAR,
    currency      VARCHAR,
    cik           VARCHAR,                      -- SEC CIK (US)
    lei           VARCHAR,                      -- for ESEF lookups (EU)
    ir_url        VARCHAR,
    list_status   VARCHAR DEFAULT 'candidate',  -- candidate | watchlist | bench | removed
    added_at      TIMESTAMPTZ DEFAULT now()
);

-- Raw documents: bytes live in data/raw/<sha[:2]>/<sha[2:4]>/<sha>.<ext> (D-003).
CREATE TABLE IF NOT EXISTS documents (
    sha256        VARCHAR PRIMARY KEY,
    ext           VARCHAR,
    size_bytes    BIGINT,
    content_type  VARCHAR,
    first_seen    TIMESTAMPTZ NOT NULL,
    stored_at     TIMESTAMPTZ DEFAULT now()
);

-- Every place a document was seen. Same bytes at two URLs = one document, two rows here.
CREATE TABLE IF NOT EXISTS document_sightings (
    url           VARCHAR NOT NULL,
    sha256        VARCHAR NOT NULL,
    company_id    VARCHAR,
    source        VARCHAR NOT NULL,             -- ir | edgar | esef | feed | rns | ...
    first_seen    TIMESTAMPTZ NOT NULL,         -- when WE first fetched it
    published_at  TIMESTAMPTZ,                  -- issuer/regulator timestamp, if known
    last_seen     TIMESTAMPTZ NOT NULL,
    observed_live BOOLEAN NOT NULL DEFAULT TRUE, -- FALSE for backfill (reconstructed)
    PRIMARY KEY (url, sha256)
);

-- Append-only facts (D-001). Point-in-time read: WHERE first_seen <= :as_of.
CREATE TABLE IF NOT EXISTS facts (
    fact_id       BIGINT PRIMARY KEY DEFAULT nextval('seq_fact_id'),
    company_id    VARCHAR NOT NULL,
    metric        VARCHAR NOT NULL,
    period_start  DATE,
    period_end    DATE,
    period_label  VARCHAR,                      -- e.g. H1-26, Q3-25, FY-24, or 'spot'
    value         DOUBLE,
    value_null_reason VARCHAR,
    unit          VARCHAR,                      -- currency code, 'shares', 'pct', 'count'
    basis         VARCHAR,                      -- reported | adjusted | ifrs | usgaap | feed
    source        VARCHAR NOT NULL,
    source_url    VARCHAR,
    source_sha256 VARCHAR,
    locator       VARCHAR,                      -- page / section / timestamp / API field
    original_snippet VARCHAR,
    first_seen    TIMESTAMPTZ NOT NULL,
    observed_live BOOLEAN NOT NULL DEFAULT TRUE,
    extractor     VARCHAR,                      -- code or prompt version that produced it
    recorded_at   TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_facts_lookup ON facts (company_id, metric, period_end);

-- Idempotent jobs (D-004).
CREATE TABLE IF NOT EXISTS job_runs (
    job           VARCHAR NOT NULL,
    entity        VARCHAR NOT NULL,
    as_of         VARCHAR NOT NULL,
    status        VARCHAR NOT NULL,             -- running | done | failed
    attempts      INTEGER NOT NULL DEFAULT 0,
    started_at    TIMESTAMPTZ,
    finished_at   TIMESTAMPTZ,
    error         VARCHAR,
    PRIMARY KEY (job, entity, as_of)
);

-- Every LLM call and every fixed charge (D-005).
CREATE TABLE IF NOT EXISTS spend_ledger (
    entry_id      BIGINT PRIMARY KEY DEFAULT nextval('seq_ledger_id'),
    occurred_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    kind          VARCHAR NOT NULL,             -- llm | subscription | other
    task          VARCHAR,
    priority      VARCHAR,
    model         VARCHAR,
    input_tokens  BIGINT,
    output_tokens BIGINT,
    cache_write_tokens BIGINT,
    cache_read_tokens  BIGINT,
    batch         BOOLEAN DEFAULT FALSE,
    cost_usd      DOUBLE NOT NULL,              -- real money spent (0 on subscription)
    notional_usd  DOUBLE,                       -- API-price equivalent, for tracking
    backend       VARCHAR,                      -- claude_cli | anthropic_api | feed
    prompt_version VARCHAR,
    note          VARCHAR
);
