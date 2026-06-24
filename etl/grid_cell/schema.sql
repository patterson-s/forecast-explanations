CREATE TABLE IF NOT EXISTS grid_cells (
    gid             INTEGER PRIMARY KEY,
    centroid_lon    DOUBLE PRECISION NOT NULL,
    centroid_lat    DOUBLE PRECISION NOT NULL,
    grid_col        INTEGER,
    grid_row        INTEGER,
    country_name    TEXT,
    country_id      INTEGER,
    in_africa       BOOLEAN NOT NULL DEFAULT FALSE,
    in_middle_east  BOOLEAN NOT NULL DEFAULT FALSE,
    geom_geojson    JSONB NOT NULL,
    neighbor_gids   INTEGER[] NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_grid_cells_country ON grid_cells (country_name);

CREATE TABLE IF NOT EXISTS forecasts (
    id                    BIGSERIAL PRIMARY KEY,
    gid                   INTEGER NOT NULL REFERENCES grid_cells(gid),
    month_id              INTEGER NOT NULL,
    variant               TEXT NOT NULL CHECK (variant IN ('baseline', 'climate')),
    probability           DOUBLE PRECISION NOT NULL,
    predicted_fatalities  DOUBLE PRECISION NOT NULL,
    risk_category         TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (gid, month_id, variant)
);
CREATE INDEX IF NOT EXISTS idx_forecasts_month_variant ON forecasts (month_id, variant);
CREATE INDEX IF NOT EXISTS idx_forecasts_gid ON forecasts (gid);

CREATE TABLE IF NOT EXISTS historical_observations (
    id          BIGSERIAL PRIMARY KEY,
    gid         INTEGER NOT NULL REFERENCES grid_cells(gid),
    month_id    INTEGER NOT NULL,
    fatalities  DOUBLE PRECISION NOT NULL,
    UNIQUE (gid, month_id)
);
CREATE INDEX IF NOT EXISTS idx_historical_gid ON historical_observations (gid);
CREATE INDEX IF NOT EXISTS idx_historical_month ON historical_observations (month_id);

CREATE TABLE IF NOT EXISTS explanations (
    id              BIGSERIAL PRIMARY KEY,
    gid             INTEGER NOT NULL REFERENCES grid_cells(gid),
    month_id        INTEGER NOT NULL,
    bluf_text       TEXT NOT NULL,
    model_used      TEXT NOT NULL,
    prompt_variant  TEXT NOT NULL DEFAULT 'grid_bluf_v1',
    context         JSONB NOT NULL,
    generated_at    TIMESTAMPTZ NOT NULL,
    UNIQUE (gid, month_id, prompt_variant)
);
CREATE INDEX IF NOT EXISTS idx_explanations_gid_month ON explanations (gid, month_id);
