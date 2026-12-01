-- Weather Data Pipeline - SQLite schema (3NF)
PRAGMA foreign_keys = ON;

-- Dimension: one row per city
CREATE TABLE IF NOT EXISTS cities (
    city_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    city_name         TEXT    NOT NULL,
    country           TEXT    NOT NULL DEFAULT '',
    latitude          REAL    CHECK (latitude  BETWEEN -90  AND 90),
    longitude         REAL    CHECK (longitude BETWEEN -180 AND 180),
    timezone_offset_s INTEGER NOT NULL DEFAULT 0,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (city_name, country)
);

-- Dimension: lookup of distinct weather descriptions
CREATE TABLE IF NOT EXISTS weather_conditions (
    condition_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    condition_name TEXT NOT NULL UNIQUE
);

-- Fact: one row per city per observation time
CREATE TABLE IF NOT EXISTS weather_data (
    record_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    city_id        INTEGER NOT NULL REFERENCES cities(city_id),
    condition_id   INTEGER REFERENCES weather_conditions(condition_id),
    observed_at    TIMESTAMP NOT NULL,              -- UTC, 'YYYY-MM-DD HH:MM:SS'
    temperature_c  REAL    NOT NULL,
    humidity       INTEGER NOT NULL CHECK (humidity BETWEEN 0 AND 100),
    pressure_hpa   REAL,
    wind_speed_mps REAL,
    rainfall_mm    REAL    NOT NULL DEFAULT 0,
    collected_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (city_id, observed_at)
);
CREATE INDEX IF NOT EXISTS idx_weather_observed ON weather_data (observed_at);
CREATE INDEX IF NOT EXISTS idx_weather_city_time ON weather_data (city_id, observed_at);

-- Operational: one row per pipeline execution
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type          TEXT NOT NULL DEFAULT 'collect' CHECK (run_type IN ('collect','backfill')),
    started_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at       TIMESTAMP,
    status            TEXT NOT NULL DEFAULT 'running'
                      CHECK (status IN ('running','success','partial','failed')),
    cities_requested  INTEGER NOT NULL DEFAULT 0,
    records_loaded    INTEGER NOT NULL DEFAULT 0,
    records_duplicate INTEGER NOT NULL DEFAULT 0,
    records_rejected  INTEGER NOT NULL DEFAULT 0,
    records_failed    INTEGER NOT NULL DEFAULT 0,
    error_message     TEXT
);

-- Alerts raised when a loaded reading crosses a threshold
CREATE TABLE IF NOT EXISTS alerts (
    alert_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    city_id    INTEGER NOT NULL REFERENCES cities(city_id),
    record_id  INTEGER REFERENCES weather_data(record_id),
    alert_type TEXT NOT NULL,
    message    TEXT NOT NULL,
    value      REAL,
    threshold  REAL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts (created_at);

-- Data-quality audit trail (rejections, extract failures, warnings)
CREATE TABLE IF NOT EXISTS data_quality_issues (
    issue_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     INTEGER REFERENCES pipeline_runs(run_id),
    city_query TEXT,
    issue_type TEXT NOT NULL,
    details    TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dq_run ON data_quality_issues (run_id);
