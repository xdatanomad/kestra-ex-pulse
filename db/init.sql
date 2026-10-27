-- Pulse demo schema. Runs once, on first start of the pulse-db container.

CREATE TABLE athletes (
    id           SERIAL PRIMARY KEY,
    name         TEXT        NOT NULL,
    age          INT         NOT NULL,
    sport        TEXT        NOT NULL,
    hr_max       INT         NOT NULL,  -- 220 - age
    rhr_baseline INT         NOT NULL,  -- resting heart rate when well rested
    color        TEXT        NOT NULL
);

-- Landing zone: exactly what the watch uploaded, untouched.
CREATE TABLE raw_syncs (
    id           SERIAL PRIMARY KEY,
    athlete_id   INT         NOT NULL,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload      JSONB       NOT NULL,
    status       TEXT        NOT NULL DEFAULT 'received',  -- received | processed | rejected
    error        TEXT,
    execution_id TEXT
);

-- Curated: cleaned and enriched by Kestra.
CREATE TABLE workouts (
    id            SERIAL PRIMARY KEY,
    athlete_id    INT         NOT NULL REFERENCES athletes(id),
    sync_id       INT,
    sport         TEXT        NOT NULL,
    started_at    TIMESTAMPTZ NOT NULL,
    duration_min  NUMERIC(6,1) NOT NULL,
    distance_km   NUMERIC(6,2) NOT NULL,
    avg_hr        INT         NOT NULL,
    max_hr_seen   INT         NOT NULL,
    calories      INT,
    steps         INT,
    hr_series     JSONB,
    zone_minutes  JSONB,                       -- {"z1":..,"z2":..,"z3":..,"z4":..,"z5":..}
    load          NUMERIC(6,1) NOT NULL,       -- duration_min * avg_hr / hr_max
    quality       TEXT        NOT NULL DEFAULT 'clean'  -- clean | flagged
);

CREATE TABLE anomalies (
    id          SERIAL PRIMARY KEY,
    athlete_id  INT         NOT NULL REFERENCES athletes(id),
    workout_id  INT,
    kind        TEXT        NOT NULL,   -- sensor_dropout | hr_spike | resting_hr_up
    detail      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE daily_stats (
    athlete_id  INT  NOT NULL REFERENCES athletes(id),
    day         DATE NOT NULL,
    workouts    INT  NOT NULL,
    minutes     NUMERIC(6,1) NOT NULL,
    km          NUMERIC(6,2) NOT NULL,
    avg_hr      INT,
    load        NUMERIC(6,1) NOT NULL,
    readiness   INT,                    -- 0-100, computed by Kestra
    PRIMARY KEY (athlete_id, day)
);

CREATE TABLE coach_notes (
    id           SERIAL PRIMARY KEY,
    athlete_id   INT         NOT NULL REFERENCES athletes(id),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    note         TEXT        NOT NULL,
    source       TEXT        NOT NULL,  -- ai | fallback
    model        TEXT,
    execution_id TEXT
);

-- Activity feed shown on the dashboard.
CREATE TABLE events (
    id           SERIAL PRIMARY KEY,
    ts           TIMESTAMPTZ NOT NULL DEFAULT now(),
    athlete_id   INT,
    kind         TEXT        NOT NULL,  -- sync | processed | rejected | anomaly | retry | coach | summary | info
    message      TEXT        NOT NULL,
    execution_id TEXT
);

CREATE INDEX ON workouts (athlete_id, started_at DESC);
CREATE INDEX ON events (ts DESC);
CREATE INDEX ON raw_syncs (status);

INSERT INTO athletes (name, age, sport, hr_max, rhr_baseline, color) VALUES
    ('Maya Chen',    29, 'run',  191, 52, '#7c5cff'),
    ('Jonas Weber',  41, 'ride', 179, 58, '#16a085'),
    ('Priya Nair',   35, 'hiit', 185, 60, '#e67e22'),
    ('Leo Santos',   23, 'swim', 197, 49, '#2980b9'),
    ('Sam Rivera',   52, 'walk', 168, 66, '#c0392b');
