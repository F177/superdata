CREATE TABLE IF NOT EXISTS financial_ts (
    company_id  TEXT        NOT NULL,
    metric      TEXT        NOT NULL,
    value       NUMERIC,
    currency    CHAR(3),
    period      DATE        NOT NULL,
    source      TEXT,
    confidence  FLOAT,
    ingested_at TIMESTAMPTZ DEFAULT NOW()
);

SELECT create_hypertable('financial_ts', 'period', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_financial_company_metric
    ON financial_ts (company_id, metric, period DESC);
