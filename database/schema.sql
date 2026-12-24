-- =============================================================================
-- QuantAI-Finance-Engine — PostgreSQL Database Schema
-- =============================================================================
-- Complete relational schema implementing the platform's data model.
-- Designed for PostgreSQL 14+ with UUID primary keys and JSONB flexibility.
--
-- Apply with:
--   psql -U quantai -d quantai_db -f database/schema.sql
--
-- Or via Docker:
--   docker exec -i quantai_postgres psql -U quantai -d quantai_db < database/schema.sql
--
-- Author: Andre Zimin
-- Version: 2.0.0
-- License: Apache-2.0
-- =============================================================================

-- =============================================================================
-- SETUP: Extensions & Configuration
-- =============================================================================

-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Enable JSONB indexing for performance
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Set default timezone to UTC
SET timezone = 'UTC';

-- =============================================================================
-- DOMAIN 1: MARKET DATA (External inputs from FRED/ECB)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: market_snapshots
-- Captures a point-in-time snapshot of market data from a specific source.
-- -----------------------------------------------------------------------------
CREATE TABLE market_snapshots (
    snapshot_id     UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp       TIMESTAMPTZ NOT NULL,
    currency        VARCHAR(3) NOT NULL CHECK (currency IN ('USD', 'EUR', 'GBP', 'JPY', 'CHF')),
    source          VARCHAR(50) NOT NULL CHECK (source IN ('FRED', 'ECB', 'Bloomberg', 'Refinitiv', 'Manual')),
    status          VARCHAR(20) NOT NULL DEFAULT 'VALID'
                        CHECK (status IN ('VALID', 'STALE', 'ERROR', 'PENDING')),
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE market_snapshots IS
    'Point-in-time snapshot of market data from external sources (FRED, ECB, etc.)';
COMMENT ON COLUMN market_snapshots.currency IS 'ISO 4217 currency code';
COMMENT ON COLUMN market_snapshots.source IS 'Data provider';

CREATE INDEX idx_market_snapshots_timestamp ON market_snapshots(timestamp DESC);
CREATE INDEX idx_market_snapshots_currency ON market_snapshots(currency);
CREATE INDEX idx_market_snapshots_source ON market_snapshots(source);
CREATE INDEX idx_market_snapshots_status ON market_snapshots(status);

-- -----------------------------------------------------------------------------
-- Table: ois_rates
-- Overnight Indexed Swap rates (SOFR, €STR, SONIA) for discount curve.
-- -----------------------------------------------------------------------------
CREATE TABLE ois_rates (
    rate_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    snapshot_id     UUID NOT NULL REFERENCES market_snapshots(snapshot_id) ON DELETE CASCADE,
    maturity        DOUBLE PRECISION NOT NULL CHECK (maturity > 0),
    rate            DOUBLE PRECISION NOT NULL,
    curve_type      VARCHAR(20) NOT NULL CHECK (curve_type IN ('SOFR', 'ESTR', 'SONIA', 'TONA')),
    day_count       VARCHAR(20) NOT NULL DEFAULT 'Act/360'
                        CHECK (day_count IN ('Act/360', 'Act/365', 'Act/365F')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (snapshot_id, maturity, curve_type)
);

COMMENT ON TABLE ois_rates IS 'Overnight Indexed Swap rates for risk-free discounting';

CREATE INDEX idx_ois_rates_snapshot ON ois_rates(snapshot_id);
CREATE INDEX idx_ois_rates_maturity ON ois_rates(maturity);

-- -----------------------------------------------------------------------------
-- Table: swap_rates
-- Interest Rate Swap rates for forward curve projection.
-- -----------------------------------------------------------------------------
CREATE TABLE swap_rates (
    rate_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    snapshot_id     UUID NOT NULL REFERENCES market_snapshots(snapshot_id) ON DELETE CASCADE,
    maturity        DOUBLE PRECISION NOT NULL CHECK (maturity > 0),
    rate            DOUBLE PRECISION NOT NULL,
    frequency       INTEGER NOT NULL DEFAULT 2 CHECK (frequency IN (1, 2, 4, 12)),
    day_count       VARCHAR(20) NOT NULL DEFAULT 'Act/360'
                        CHECK (day_count IN ('Act/360', '30/360', 'Act/365F')),
    tenor           VARCHAR(10) NOT NULL DEFAULT '3M'
                        CHECK (tenor IN ('1M', '3M', '6M', '12M')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (snapshot_id, maturity, tenor)
);

COMMENT ON TABLE swap_rates IS 'Interest Rate Swap rates for forward curve projection';

CREATE INDEX idx_swap_rates_snapshot ON swap_rates(snapshot_id);
CREATE INDEX idx_swap_rates_maturity ON swap_rates(maturity);

-- -----------------------------------------------------------------------------
-- Table: yield_curves
-- Computed yield curves (market or model-fitted) across maturities.
-- -----------------------------------------------------------------------------
CREATE TABLE yield_curves (
    curve_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    snapshot_id     UUID NOT NULL REFERENCES market_snapshots(snapshot_id) ON DELETE CASCADE,
    model           VARCHAR(30) NOT NULL
                        CHECK (model IN ('Market', 'Vasicek', 'HullWhite', 'CIR', 'NelsonSiegel')),
    maturity        DOUBLE PRECISION NOT NULL CHECK (maturity >= 0),
    zcb_price       DOUBLE PRECISION NOT NULL CHECK (zcb_price > 0 AND zcb_price <= 1),
    spot_rate       DOUBLE PRECISION,
    forward_rate    DOUBLE PRECISION,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (snapshot_id, model, maturity)
);

COMMENT ON TABLE yield_curves IS 'Computed yield curves at specific maturities';

CREATE INDEX idx_yield_curves_snapshot ON yield_curves(snapshot_id);
CREATE INDEX idx_yield_curves_model ON yield_curves(model);
CREATE INDEX idx_yield_curves_maturity ON yield_curves(maturity);

-- =============================================================================
-- DOMAIN 2: MODEL CONFIGURATION & PARAMETERS
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: model_configs
-- Master record for each calibrated model instance.
-- -----------------------------------------------------------------------------
CREATE TABLE model_configs (
    model_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_type          VARCHAR(30) NOT NULL
                            CHECK (model_type IN ('Vasicek', 'CIR', 'HullWhite', 'SABR', 'JumpDiffusion')),
    calibrated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    calibration_method  VARCHAR(30) NOT NULL
                            CHECK (calibration_method IN ('L-BFGS-B', 'AI_NN', 'Bootstrap', 'MLE', 'Bayesian')),
    fit_error           DOUBLE PRECISION CHECK (fit_error >= 0),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    snapshot_id         UUID REFERENCES market_snapshots(snapshot_id) ON DELETE SET NULL,
    notes               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE model_configs IS 'Master record for calibrated short-rate and volatility models';

CREATE INDEX idx_model_configs_type ON model_configs(model_type);
CREATE INDEX idx_model_configs_active ON model_configs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_model_configs_calibrated ON model_configs(calibrated_at DESC);

-- -----------------------------------------------------------------------------
-- Table: vasicek_params
-- Parameters for Vasicek short-rate model: dr = κ(θ - r)dt + σdW
-- -----------------------------------------------------------------------------
CREATE TABLE vasicek_params (
    param_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id        UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE CASCADE,
    r0              DOUBLE PRECISION NOT NULL,
    kappa           DOUBLE PRECISION NOT NULL CHECK (kappa > 0),
    theta           DOUBLE PRECISION NOT NULL,
    sigma           DOUBLE PRECISION NOT NULL CHECK (sigma > 0),
    r0_std          DOUBLE PRECISION,
    kappa_std       DOUBLE PRECISION,
    theta_std       DOUBLE PRECISION,
    sigma_std       DOUBLE PRECISION,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_id)
);

COMMENT ON TABLE vasicek_params IS 'Vasicek model parameters: dr = κ(θ - r)dt + σdW';

-- -----------------------------------------------------------------------------
-- Table: cir_params
-- Parameters for CIR model (ensures non-negative rates via Feller condition).
-- -----------------------------------------------------------------------------
CREATE TABLE cir_params (
    param_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id            UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE CASCADE,
    r0                  DOUBLE PRECISION NOT NULL,
    kappa               DOUBLE PRECISION NOT NULL CHECK (kappa > 0),
    theta               DOUBLE PRECISION NOT NULL CHECK (theta >= 0),
    sigma               DOUBLE PRECISION NOT NULL CHECK (sigma > 0),
    feller_satisfied    BOOLEAN GENERATED ALWAYS AS
                            (2 * kappa * theta > sigma * sigma) STORED,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_id)
);

COMMENT ON TABLE cir_params IS 'CIR model parameters with Feller condition check';

-- -----------------------------------------------------------------------------
-- Table: hull_white_params
-- Parameters for Hull-White one-factor model (extends Vasicek with time-dependent θ).
-- -----------------------------------------------------------------------------
CREATE TABLE hull_white_params (
    param_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id            UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE CASCADE,
    r0                  DOUBLE PRECISION NOT NULL,
    kappa               DOUBLE PRECISION NOT NULL CHECK (kappa > 0),
    sigma               DOUBLE PRECISION NOT NULL CHECK (sigma > 0),
    convexity_adj       DOUBLE PRECISION,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_id)
);

COMMENT ON TABLE hull_white_params IS 'Hull-White one-factor model parameters';

-- -----------------------------------------------------------------------------
-- Table: sabr_params
-- Parameters for SABR stochastic volatility model (Hagan et al. 2002).
-- -----------------------------------------------------------------------------
CREATE TABLE sabr_params (
    param_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id            UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE CASCADE,
    forward_rate        DOUBLE PRECISION NOT NULL CHECK (forward_rate > 0),
    expiry              DOUBLE PRECISION NOT NULL CHECK (expiry > 0),
    alpha               DOUBLE PRECISION NOT NULL CHECK (alpha > 0),
    beta                DOUBLE PRECISION NOT NULL CHECK (beta BETWEEN 0 AND 1),
    rho                 DOUBLE PRECISION NOT NULL CHECK (rho BETWEEN -1 AND 1),
    nu                  DOUBLE PRECISION NOT NULL CHECK (nu > 0),
    calibration_loss    DOUBLE PRECISION CHECK (calibration_loss >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_id)
);

COMMENT ON TABLE sabr_params IS 'SABR stochastic volatility model parameters (Hagan 2002)';

-- -----------------------------------------------------------------------------
-- Table: jump_diffusion_params
-- Parameters for Vasicek + Compound Poisson Jump process.
-- -----------------------------------------------------------------------------
CREATE TABLE jump_diffusion_params (
    param_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id        UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE CASCADE,
    r0              DOUBLE PRECISION NOT NULL,
    kappa           DOUBLE PRECISION NOT NULL CHECK (kappa > 0),
    theta           DOUBLE PRECISION NOT NULL,
    sigma           DOUBLE PRECISION NOT NULL CHECK (sigma > 0),
    lambda_j        DOUBLE PRECISION NOT NULL CHECK (lambda_j >= 0),
    mu_j            DOUBLE PRECISION NOT NULL,
    sigma_j         DOUBLE PRECISION NOT NULL CHECK (sigma_j > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_id)
);

COMMENT ON TABLE jump_diffusion_params IS 'Vasicek + Compound Poisson Jump parameters';

-- =============================================================================
-- DOMAIN 3: PRICING & RISK RESULTS
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: pricing_results
-- Results from derivative pricing (Caplets, Caps, Swaptions, Bermudans).
-- -----------------------------------------------------------------------------
CREATE TABLE pricing_results (
    price_id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id            UUID NOT NULL REFERENCES model_configs(model_id) ON DELETE RESTRICT,
    instrument          VARCHAR(30) NOT NULL
                            CHECK (instrument IN ('Caplet', 'Cap', 'Swaption', 'Bermudan', 'Floor', 'Floorlet')),
    price               DOUBLE PRECISION NOT NULL,
    currency            VARCHAR(3) NOT NULL DEFAULT 'USD'
                            CHECK (currency IN ('USD', 'EUR', 'GBP')),
    n_paths             INTEGER CHECK (n_paths > 0),
    compute_time_ms     DOUBLE PRECISION CHECK (compute_time_ms >= 0),
    from_cache          BOOLEAN NOT NULL DEFAULT FALSE,
    cache_key           VARCHAR(100),
    computed_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata            JSONB DEFAULT '{}'::jsonb
);

COMMENT ON TABLE pricing_results IS 'Derivative pricing results with computation metadata';

CREATE INDEX idx_pricing_model ON pricing_results(model_id);
CREATE INDEX idx_pricing_instrument ON pricing_results(instrument);
CREATE INDEX idx_pricing_computed ON pricing_results(computed_at DESC);
CREATE INDEX idx_pricing_currency ON pricing_results(currency);
CREATE INDEX idx_pricing_cache ON pricing_results(cache_key) WHERE cache_key IS NOT NULL;
CREATE INDEX idx_pricing_metadata ON pricing_results USING GIN (metadata);

-- -----------------------------------------------------------------------------
-- Table: xva_results
-- Counterparty credit risk adjustments (CVA, DVA, FVA).
-- -----------------------------------------------------------------------------
CREATE TABLE xva_results (
    xva_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pricing_id      UUID NOT NULL REFERENCES pricing_results(price_id) ON DELETE CASCADE,
    cva_usd         DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (cva_usd >= 0),
    dva_usd         DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (dva_usd >= 0),
    fva_usd         DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (fva_usd >= 0),
    hazard_rate     DOUBLE PRECISION NOT NULL CHECK (hazard_rate >= 0),
    recovery_rate   DOUBLE PRECISION NOT NULL CHECK (recovery_rate BETWEEN 0 AND 1),
    n_paths         INTEGER NOT NULL CHECK (n_paths > 0),
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (pricing_id)
);

COMMENT ON TABLE xva_results IS 'Counterparty credit risk adjustments (CVA/DVA/FVA)';

CREATE INDEX idx_xva_pricing ON xva_results(pricing_id);
CREATE INDEX idx_xva_computed ON xva_results(computed_at DESC);

-- -----------------------------------------------------------------------------
-- Table: exposure_profiles
-- Expected Exposure and PFE at each monitoring time for XVA.
-- -----------------------------------------------------------------------------
CREATE TABLE exposure_profiles (
    exposure_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    xva_id              UUID NOT NULL REFERENCES xva_results(xva_id) ON DELETE CASCADE,
    monitoring_time     DOUBLE PRECISION NOT NULL CHECK (monitoring_time >= 0),
    expected_exposure   DOUBLE PRECISION NOT NULL CHECK (expected_exposure >= 0),
    pfe_95              DOUBLE PRECISION CHECK (pfe_95 >= 0),
    pfe_99              DOUBLE PRECISION CHECK (pfe_99 >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (xva_id, monitoring_time)
);

COMMENT ON TABLE exposure_profiles IS 'Expected Exposure and PFE at monitoring times';

CREATE INDEX idx_exposure_xva ON exposure_profiles(xva_id);
CREATE INDEX idx_exposure_time ON exposure_profiles(monitoring_time);

-- -----------------------------------------------------------------------------
-- Table: greeks_results
-- Sensitivities (Delta, Gamma, Vega, Theta, Rho) computed via autodiff.
-- -----------------------------------------------------------------------------
CREATE TABLE greeks_results (
    greeks_id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pricing_id          UUID NOT NULL REFERENCES pricing_results(price_id) ON DELETE CASCADE,
    delta               DOUBLE PRECISION,
    gamma               DOUBLE PRECISION,
    vega                DOUBLE PRECISION,
    theta_greek         DOUBLE PRECISION,
    rho_greek           DOUBLE PRECISION,
    method              VARCHAR(20) NOT NULL DEFAULT 'Autodiff'
                            CHECK (method IN ('Autodiff', 'FiniteDiff', 'Pathwise', 'LikelihoodRatio')),
    compute_time_ms     DOUBLE PRECISION CHECK (compute_time_ms >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (pricing_id, method)
);

COMMENT ON TABLE greeks_results IS 'Risk sensitivities (Greeks) for pricing results';

CREATE INDEX idx_greeks_pricing ON greeks_results(pricing_id);
CREATE INDEX idx_greeks_method ON greeks_results(method);

-- =============================================================================
-- DOMAIN 4: NLP & AI SENTIMENT PIPELINE
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: nlp_events
-- Raw Central Bank speeches, FOMC minutes, press conferences.
-- -----------------------------------------------------------------------------
CREATE TABLE nlp_events (
    event_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp       TIMESTAMPTZ NOT NULL,
    source          VARCHAR(20) NOT NULL
                        CHECK (source IN ('FED', 'ECB', 'BOE', 'BOJ', 'SNB', 'Other')),
    raw_text        TEXT NOT NULL,
    speaker         VARCHAR(200),
    event_type      VARCHAR(30) NOT NULL
                        CHECK (event_type IN ('FOMC', 'PressConf', 'Speech', 'Minutes', 'Testimony')),
    language        VARCHAR(5) NOT NULL DEFAULT 'en'
                        CHECK (language IN ('en', 'de', 'fr', 'it', 'es', 'ja')),
    url             TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE nlp_events IS 'Raw Central Bank communications for NLP processing';

CREATE INDEX idx_nlp_events_timestamp ON nlp_events(timestamp DESC);
CREATE INDEX idx_nlp_events_source ON nlp_events(source);
CREATE INDEX idx_nlp_events_type ON nlp_events(event_type);

-- Full-text search index for text queries
CREATE INDEX idx_nlp_events_text_search ON nlp_events
    USING GIN (to_tsvector('english', raw_text));

-- -----------------------------------------------------------------------------
-- Table: sentiment_results
-- LLM-parsed sentiment scores and regime classifications.
-- -----------------------------------------------------------------------------
CREATE TABLE sentiment_results (
    sentiment_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_id            UUID NOT NULL REFERENCES nlp_events(event_id) ON DELETE CASCADE,
    sentiment_score     DOUBLE PRECISION NOT NULL CHECK (sentiment_score BETWEEN -1 AND 1),
    regime              VARCHAR(30) NOT NULL
                            CHECK (regime IN ('SoftLanding', 'Stagflation', 'Recession', 'Overheating', 'Unknown')),
    llm_model           VARCHAR(100) NOT NULL,
    inference_time_ms   DOUBLE PRECISION CHECK (inference_time_ms >= 0),
    confidence          DOUBLE PRECISION CHECK (confidence BETWEEN 0 AND 1),
    raw_llm_output      JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (event_id, llm_model)
);

COMMENT ON TABLE sentiment_results IS 'LLM-parsed sentiment scores and regime classifications';

CREATE INDEX idx_sentiment_event ON sentiment_results(event_id);
CREATE INDEX idx_sentiment_score ON sentiment_results(sentiment_score);
CREATE INDEX idx_sentiment_regime ON sentiment_results(regime);
CREATE INDEX idx_sentiment_model ON sentiment_results(llm_model);
CREATE INDEX idx_sentiment_created ON sentiment_results(created_at DESC);

-- -----------------------------------------------------------------------------
-- Table: quant_mappings
-- Neural network mapping from sentiment → SDE parameters (λ, θ).
-- -----------------------------------------------------------------------------
CREATE TABLE quant_mappings (
    mapping_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sentiment_id        UUID NOT NULL REFERENCES sentiment_results(sentiment_id) ON DELETE CASCADE,
    predicted_lambda    DOUBLE PRECISION NOT NULL CHECK (predicted_lambda >= 0),
    theta_shift         DOUBLE PRECISION NOT NULL,
    bridge_model        VARCHAR(100) NOT NULL,
    mapped_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata            JSONB DEFAULT '{}'::jsonb
);

COMMENT ON TABLE quant_mappings IS 'Neural network mapping: sentiment → SDE parameters';

CREATE INDEX idx_mapping_sentiment ON quant_mappings(sentiment_id);
CREATE INDEX idx_mapping_lambda ON quant_mappings(predicted_lambda);
CREATE INDEX idx_mapping_created ON quant_mappings(mapped_at DESC);

-- =============================================================================
-- DOMAIN 5: INFRASTRUCTURE (Cache, Tasks, Streaming)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: cache_entries
-- Redis cache entries persisted for audit and recovery.
-- -----------------------------------------------------------------------------
CREATE TABLE cache_entries (
    cache_key       VARCHAR(100) PRIMARY KEY,
    namespace       VARCHAR(30) NOT NULL
                        CHECK (namespace IN ('pricing', 'sabr', 'bermudan', 'xva', 'explorer')),
    function_name   VARCHAR(100) NOT NULL,
    result_value    JSONB NOT NULL,
    ttl_seconds     INTEGER NOT NULL CHECK (ttl_seconds > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at      TIMESTAMPTZ NOT NULL,
    size_bytes      INTEGER NOT NULL CHECK (size_bytes >= 0),
    hit_count       INTEGER NOT NULL DEFAULT 0
);

COMMENT ON TABLE cache_entries IS 'Persistent record of Redis cache entries';

CREATE INDEX idx_cache_namespace ON cache_entries(namespace);
CREATE INDEX idx_cache_function ON cache_entries(function_name);
CREATE INDEX idx_cache_expires ON cache_entries(expires_at);

-- -----------------------------------------------------------------------------
-- Table: cache_metrics
-- Time-series of cache hits/misses for monitoring.
-- PARTITIONED by month for performance.
-- -----------------------------------------------------------------------------
CREATE TABLE cache_metrics (
    metric_id       UUID NOT NULL DEFAULT uuid_generate_v4(),
    timestamp       TIMESTAMPTZ NOT NULL,
    function_name   VARCHAR(100) NOT NULL,
    status          VARCHAR(10) NOT NULL CHECK (status IN ('HIT', 'MISS')),
    latency_ms      DOUBLE PRECISION NOT NULL CHECK (latency_ms >= 0),
    PRIMARY KEY (metric_id, timestamp)
) PARTITION BY RANGE (timestamp);

COMMENT ON TABLE cache_metrics IS 'Time-series of cache hit/miss metrics (partitioned by month)';

-- Create initial partitions (extend as needed)
CREATE TABLE cache_metrics_y2026m01 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
CREATE TABLE cache_metrics_y2026m02 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
CREATE TABLE cache_metrics_y2026m03 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
CREATE TABLE cache_metrics_y2026m04 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');
CREATE TABLE cache_metrics_y2026m05 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');
CREATE TABLE cache_metrics_y2026m06 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');
CREATE TABLE cache_metrics_y2026m07 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-07-01') TO ('2026-08-01');
CREATE TABLE cache_metrics_y2026m08 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
CREATE TABLE cache_metrics_y2026m09 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');
CREATE TABLE cache_metrics_y2026m10 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');
CREATE TABLE cache_metrics_y2026m11 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
CREATE TABLE cache_metrics_y2026m12 PARTITION OF cache_metrics
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE INDEX idx_cache_metrics_ts ON cache_metrics(timestamp DESC);
CREATE INDEX idx_cache_metrics_fn ON cache_metrics(function_name);
CREATE INDEX idx_cache_metrics_status ON cache_metrics(status);

-- -----------------------------------------------------------------------------
-- Table: celery_tasks
-- Async task tracking (XVA calculations, deep hedging training, etc.).
-- -----------------------------------------------------------------------------
CREATE TABLE celery_tasks (
    task_id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_type           VARCHAR(100) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                            CHECK (status IN ('PENDING', 'STARTED', 'PROGRESS', 'SUCCESS', 'FAILURE', 'RETRY', 'REVOKED')),
    progress_percent    INTEGER CHECK (progress_percent BETWEEN 0 AND 100),
    status_message      TEXT,
    result_payload      JSONB,
    error_message       TEXT,
    queued_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    retry_count         INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    worker_id           VARCHAR(100),
    metadata            JSONB DEFAULT '{}'::jsonb
);

COMMENT ON TABLE celery_tasks IS 'Async task tracking for Celery workers';

CREATE INDEX idx_celery_status ON celery_tasks(status);
CREATE INDEX idx_celery_type ON celery_tasks(task_type);
CREATE INDEX idx_celery_queued ON celery_tasks(queued_at DESC);
CREATE INDEX idx_celery_worker ON celery_tasks(worker_id);

-- -----------------------------------------------------------------------------
-- Table: kafka_events
-- Record of Kafka events for audit and replay.
-- PARTITIONED by day for high-volume streaming data.
-- -----------------------------------------------------------------------------
CREATE TABLE kafka_events (
    event_uuid      UUID NOT NULL DEFAULT uuid_generate_v4(),
    offset_id       BIGINT NOT NULL,
    topic           VARCHAR(100) NOT NULL,
    partition_num   INTEGER NOT NULL CHECK (partition_num >= 0),
    payload         JSONB NOT NULL,
    produced_at     TIMESTAMPTZ NOT NULL,
    producer_id     VARCHAR(100),
    consumer_group  VARCHAR(100),
    consumed_at     TIMESTAMPTZ,
    PRIMARY KEY (event_uuid, produced_at)
) PARTITION BY RANGE (produced_at);

COMMENT ON TABLE kafka_events IS 'Kafka event audit log (partitioned by day)';

-- Create daily partitions for current month
CREATE TABLE kafka_events_20261219 PARTITION OF kafka_events
    FOR VALUES FROM ('2026-12-19') TO ('2026-12-20');
CREATE TABLE kafka_events_20261220 PARTITION OF kafka_events
    FOR VALUES FROM ('2026-12-20') TO ('2026-12-21');
CREATE TABLE kafka_events_20261221 PARTITION OF kafka_events
    FOR VALUES FROM ('2026-12-21') TO ('2026-12-22');

CREATE INDEX idx_kafka_topic ON kafka_events(topic);
CREATE INDEX idx_kafka_produced ON kafka_events(produced_at DESC);
CREATE INDEX idx_kafka_payload ON kafka_events USING GIN (payload);

-- =============================================================================
-- DOMAIN 6: MLOPS & OBSERVABILITY
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Table: mlflow_runs
-- MLflow experiment tracking for AI model governance.
-- -----------------------------------------------------------------------------
CREATE TABLE mlflow_runs (
    run_id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    experiment_name     VARCHAR(200) NOT NULL,
    run_type            VARCHAR(30) NOT NULL
                            CHECK (run_type IN ('training', 'inference', 'calibration', 'evaluation')),
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at            TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL DEFAULT 'RUNNING'
                            CHECK (status IN ('RUNNING', 'FINISHED', 'FAILED', 'KILLED')),
    parameters          JSONB DEFAULT '{}'::jsonb,
    metrics             JSONB DEFAULT '{}'::jsonb,
    model_artifact      TEXT,
    tags                JSONB DEFAULT '{}'::jsonb,
    duration_seconds    DOUBLE PRECISION GENERATED ALWAYS AS
                            (EXTRACT(EPOCH FROM (ended_at - started_at))) STORED
);

COMMENT ON TABLE mlflow_runs IS 'MLflow experiment tracking for AI model governance';

CREATE INDEX idx_mlflow_experiment ON mlflow_runs(experiment_name);
CREATE INDEX idx_mlflow_type ON mlflow_runs(run_type);
CREATE INDEX idx_mlflow_status ON mlflow_runs(status);
CREATE INDEX idx_mlflow_started ON mlflow_runs(started_at DESC);
CREATE INDEX idx_mlflow_params ON mlflow_runs USING GIN (parameters);
CREATE INDEX idx_mlflow_metrics ON mlflow_runs USING GIN (metrics);

-- -----------------------------------------------------------------------------
-- Table: drift_checks
-- Concept drift detection results for AI model safety.
-- -----------------------------------------------------------------------------
CREATE TABLE drift_checks (
    check_id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    mahalanobis_distance    DOUBLE PRECISION NOT NULL CHECK (mahalanobis_distance >= 0),
    threshold               DOUBLE PRECISION NOT NULL DEFAULT 3.0 CHECK (threshold > 0),
    is_drift                BOOLEAN NOT NULL,
    regime_detected         VARCHAR(30),
    action_taken            VARCHAR(30) NOT NULL
                                CHECK (action_taken IN ('AI_MODEL', 'CLASSICAL_FALLBACK', 'ALERT', 'NONE')),
    pca_scores              JSONB,
    model_id                UUID REFERENCES model_configs(model_id) ON DELETE SET NULL,
    metadata                JSONB DEFAULT '{}'::jsonb
);

COMMENT ON TABLE drift_checks IS 'Concept drift detection results for AI model safety';

CREATE INDEX idx_drift_timestamp ON drift_checks(timestamp DESC);
CREATE INDEX idx_drift_is_drift ON drift_checks(is_drift) WHERE is_drift = TRUE;
CREATE INDEX idx_drift_action ON drift_checks(action_taken);
CREATE INDEX idx_drift_model ON drift_checks(model_id);

-- -----------------------------------------------------------------------------
-- Table: system_metrics
-- Prometheus-compatible system metrics (CPU, RAM, GPU, etc.).
-- PARTITIONED by month.
-- -----------------------------------------------------------------------------
CREATE TABLE system_metrics (
    metric_id       UUID NOT NULL DEFAULT uuid_generate_v4(),
    timestamp       TIMESTAMPTZ NOT NULL,
    metric_name     VARCHAR(100) NOT NULL,
    metric_value    DOUBLE PRECISION NOT NULL,
    unit            VARCHAR(20) CHECK (unit IN ('percent', 'bytes', 'seconds', 'count', 'ratio')),
    source          VARCHAR(50) CHECK (source IN ('fastapi', 'celery_worker', 'redis', 'kafka', 'host')),
    labels          JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (metric_id, timestamp)
) PARTITION BY RANGE (timestamp);

COMMENT ON TABLE system_metrics IS 'Prometheus-compatible system metrics (partitioned by month)';

-- Create partitions
CREATE TABLE system_metrics_y2026m12 PARTITION OF system_metrics
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE INDEX idx_system_metrics_name ON system_metrics(metric_name);
CREATE INDEX idx_system_metrics_ts ON system_metrics(timestamp DESC);
CREATE INDEX idx_system_metrics_source ON system_metrics(source);

-- =============================================================================
-- AUTOMATION: Triggers & Functions
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Function: update_updated_at_column
-- Automatically updates `updated_at` on row modification.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply to tables with updated_at
CREATE TRIGGER trg_market_snapshots_updated
    BEFORE UPDATE ON market_snapshots
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trg_model_configs_updated
    BEFORE UPDATE ON model_configs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- -----------------------------------------------------------------------------
-- Function: cleanup_expired_cache
-- Removes expired cache entries (run periodically via pg_cron).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION cleanup_expired_cache()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    WITH deleted AS (
        DELETE FROM cache_entries
        WHERE expires_at < NOW()
        RETURNING *
    )
    SELECT COUNT(*) INTO deleted_count FROM deleted;

    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Function: compute_cache_hit_rate
-- Computes cache hit rate for a given time window.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION compute_cache_hit_rate(
    start_time TIMESTAMPTZ DEFAULT NOW() - INTERVAL '1 hour',
    end_time TIMESTAMPTZ DEFAULT NOW()
)
RETURNS TABLE (
    function_name VARCHAR(100),
    total_calls BIGINT,
    hit_count BIGINT,
    hit_rate DOUBLE PRECISION
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        cm.function_name,
        COUNT(*)::BIGINT AS total_calls,
        COUNT(*) FILTER (WHERE cm.status = 'HIT')::BIGINT AS hit_count,
        CASE
            WHEN COUNT(*) = 0 THEN 0.0
            ELSE (COUNT(*) FILTER (WHERE cm.status = 'HIT')::DOUBLE PRECISION / COUNT(*)::DOUBLE PRECISION) * 100
        END AS hit_rate
    FROM cache_metrics cm
    WHERE cm.timestamp BETWEEN start_time AND end_time
    GROUP BY cm.function_name
    ORDER BY total_calls DESC;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- VIEWS: Common Queries
-- =============================================================================

-- -----------------------------------------------------------------------------
-- View: v_active_models
-- Currently active models with their parameters.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_active_models AS
SELECT
    mc.model_id,
    mc.model_type,
    mc.calibrated_at,
    mc.calibration_method,
    mc.fit_error,
    mc.snapshot_id,
    COALESCE(vp.r0, cp.r0, hwp.r0, jdp.r0) AS r0,
    COALESCE(vp.kappa, cp.kappa, hwp.kappa, jdp.kappa) AS kappa,
    COALESCE(vp.theta, cp.theta, jdp.theta) AS theta,
    COALESCE(vp.sigma, cp.sigma, hwp.sigma, jdp.sigma) AS sigma,
    CASE
        WHEN vp.param_id IS NOT NULL THEN 'Vasicek'
        WHEN cp.param_id IS NOT NULL THEN 'CIR'
        WHEN hwp.param_id IS NOT NULL THEN 'HullWhite'
        WHEN sabr.param_id IS NOT NULL THEN 'SABR'
        WHEN jdp.param_id IS NOT NULL THEN 'JumpDiffusion'
    END AS resolved_type
FROM model_configs mc
LEFT JOIN vasicek_params vp ON vp.model_id = mc.model_id
LEFT JOIN cir_params cp ON cp.model_id = mc.model_id
LEFT JOIN hull_white_params hwp ON hwp.model_id = mc.model_id
LEFT JOIN sabr_params sabr ON sabr.model_id = mc.model_id
LEFT JOIN jump_diffusion_params jdp ON jdp.model_id = mc.model_id
WHERE mc.is_active = TRUE;

COMMENT ON VIEW v_active_models IS 'Currently active models with resolved parameters';

-- -----------------------------------------------------------------------------
-- View: v_recent_pricing
-- Recent pricing results with model info.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_recent_pricing AS
SELECT
    pr.price_id,
    pr.instrument,
    pr.price,
    pr.currency,
    pr.compute_time_ms,
    pr.from_cache,
    pr.computed_at,
    mc.model_type,
    mc.calibration_method,
    ms.timestamp AS market_timestamp,
    ms.currency AS market_currency
FROM pricing_results pr
JOIN model_configs mc ON mc.model_id = pr.model_id
LEFT JOIN market_snapshots ms ON ms.snapshot_id = mc.snapshot_id
ORDER BY pr.computed_at DESC
LIMIT 1000;

COMMENT ON VIEW v_recent_pricing IS 'Recent pricing results with model and market context';

-- -----------------------------------------------------------------------------
-- View: v_nlp_pipeline_status
-- Latest NLP events with sentiment and quant mapping.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_nlp_pipeline_status AS
SELECT
    ne.event_id,
    ne.timestamp,
    ne.source,
    ne.speaker,
    ne.event_type,
    LEFT(ne.raw_text, 200) AS text_preview,
    sr.sentiment_score,
    sr.regime,
    sr.llm_model,
    sr.confidence,
    qm.predicted_lambda,
    qm.theta_shift,
    qm.bridge_model
FROM nlp_events ne
LEFT JOIN sentiment_results sr ON sr.event_id = ne.event_id
LEFT JOIN quant_mappings qm ON qm.sentiment_id = sr.sentiment_id
ORDER BY ne.timestamp DESC;

COMMENT ON VIEW v_nlp_pipeline_status IS 'Latest NLP events with sentiment and quant mapping';

-- -----------------------------------------------------------------------------
-- View: v_drift_summary
-- Recent drift checks with action summary.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_drift_summary AS
SELECT
    dc.check_id,
    dc.timestamp,
    dc.mahalanobis_distance,
    dc.threshold,
    dc.is_drift,
    dc.action_taken,
    dc.regime_detected,
    mc.model_type,
    CASE
        WHEN dc.mahalanobis_distance < dc.threshold * 0.8 THEN 'SAFE'
        WHEN dc.mahalanobis_distance < dc.threshold THEN 'WARNING'
        ELSE 'CRITICAL'
    END AS risk_level
FROM drift_checks dc
LEFT JOIN model_configs mc ON mc.model_id = dc.model_id
ORDER BY dc.timestamp DESC;

COMMENT ON VIEW v_drift_summary IS 'Recent drift checks with risk level classification';

-- =============================================================================
-- SEED DATA (Optional)
-- =============================================================================

-- Insert a sample market snapshot for testing
INSERT INTO market_snapshots (timestamp, currency, source, status, notes)
VALUES (
    '2026-12-19 10:00:00+00',
    'USD',
    'FRED',
    'VALID',
    'Sample USD market data for testing'
) ON CONFLICT DO NOTHING;

-- =============================================================================
-- GRANTS & ROLES (Customize for your environment)
-- =============================================================================

-- Create application roles (uncomment and customize)
-- CREATE ROLE quantai_app LOGIN PASSWORD 'change_me';
-- CREATE ROLE quantai_readonly LOGIN PASSWORD 'change_me';
-- CREATE ROLE quantai_admin LOGIN PASSWORD 'change_me';

-- Grant permissions
-- GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO quantai_app;
-- GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO quantai_app;
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO quantai_readonly;
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO quantai_admin;

-- =============================================================================
-- END OF SCHEMA
-- =============================================================================