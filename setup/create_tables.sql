-- Create Delta tables for AGF FX Research Agent
-- Replace ${catalog} and ${schema} with your actual values before running,
-- or use the 01_setup notebook which substitutes them automatically.

CREATE SCHEMA IF NOT EXISTS ${catalog}.${schema};

-- Bronze: raw email data, no processing
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.bronze_emails (
    id STRING,
    sender STRING,
    subject STRING,
    body_html STRING,
    body_text STRING,
    attachment_names ARRAY<STRING>,
    attachment_data ARRAY<STRING>,
    urls_found ARRAY<STRING>,
    received_at TIMESTAMP,
    ingested_at TIMESTAMP,
    processed BOOLEAN DEFAULT FALSE
)
USING DELTA
COMMENT 'Raw broker research emails ingested from Power Automate';

-- Silver: parsed and classified research
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.silver_parsed_research (
    id STRING,
    bronze_id STRING,
    broker STRING,
    is_broker BOOLEAN,
    classification STRING,
    classification_confidence FLOAT,
    sub_topics ARRAY<STRING>,
    source_type STRING,
    extracted_text STRING,
    parsed_at TIMESTAMP,
    summarized BOOLEAN DEFAULT FALSE
)
USING DELTA
COMMENT 'Parsed and LLM-classified broker research';

-- Gold: summarized and queryable research
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.gold_research_summaries (
    id STRING,
    silver_id STRING,
    broker STRING,
    classification STRING,
    date DATE,
    summary_json STRING,
    usdcad_stance STRING,
    usdcad_forecast STRING,
    boc_view STRING,
    fed_view STRING,
    hedging_implications STRING,
    key_points ARRAY<STRING>,
    summary_text STRING,
    created_at TIMESTAMP
)
USING DELTA
COMMENT 'LLM-summarized research with structured fields';

-- Theses: FX pair stances and hedge recommendations
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.theses (
    pair STRING,
    stance STRING,
    bull_case STRING,
    bear_case STRING,
    target_rate FLOAT,
    key_catalyst STRING,
    hedge_recommendation STRING,
    timeframe STRING,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
USING DELTA
COMMENT 'Active FX theses and hedging stances';

-- FX alerts: triggered by market monitoring
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.fx_alerts (
    id STRING,
    alert_type STRING,
    pair STRING,
    message STRING,
    severity STRING,
    market_data_json STRING,
    created_at TIMESTAMP
)
USING DELTA
COMMENT 'Market alerts triggered by monitoring jobs';

-- Morning briefings
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.morning_briefings (
    id STRING,
    date DATE,
    briefing_text STRING,
    market_snapshot_json STRING,
    broker_research_count INT,
    created_at TIMESTAMP
)
USING DELTA
COMMENT 'Daily morning FX briefings';

-- Broker list: known broker domains
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.broker_list (
    domain STRING,
    broker_name STRING,
    active BOOLEAN DEFAULT TRUE
)
USING DELTA
COMMENT 'Known broker email domains';

-- Config: key-value store for runtime config
CREATE TABLE IF NOT EXISTS ${catalog}.${schema}.config (
    key STRING,
    value STRING
)
USING DELTA
COMMENT 'Key-value configuration store';
