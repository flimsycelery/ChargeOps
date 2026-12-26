CREATE TABLE stations (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE chargers (
    id            TEXT PRIMARY KEY,
    station_id    INT NOT NULL REFERENCES stations(id),
    vendor        TEXT,
    last_seen_at  TIMESTAMPTZ
);

CREATE TABLE connectors (
    charger_id    TEXT NOT NULL REFERENCES chargers(id),
    connector_no  INT NOT NULL,
    status        TEXT,
    PRIMARY KEY (charger_id, connector_no)
);

CREATE TABLE charger_events (
    id            BIGSERIAL PRIMARY KEY,
    charger_id    TEXT NOT NULL,
    message_id    TEXT NOT NULL,
    action        TEXT NOT NULL,
    payload       JSONB NOT NULL,
    dedup_key     TEXT NOT NULL,
    duplicate_of  BIGINT REFERENCES charger_events(id),
    charger_time  TIMESTAMPTZ,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON charger_events (dedup_key);
CREATE INDEX ON charger_events (charger_id, received_at);

CREATE TABLE charging_sessions (
    id                 SERIAL PRIMARY KEY,  -- the transactionId we issue
    charger_id         TEXT NOT NULL REFERENCES chargers(id),
    connector_no       INT,
    reported_tx_id     INT,                 -- ID sent in StopTransaction
    id_tag             TEXT,
    started_at         TIMESTAMPTZ,
    stopped_at         TIMESTAMPTZ,
    meter_start_wh     INT,
    meter_stop_wh      INT,
    stop_reason        TEXT,
    outcome            TEXT CHECK (outcome IN ('successful','failed','unknown')),
    outcome_reason     TEXT
);

CREATE TABLE meter_values (
    id           BIGSERIAL PRIMARY KEY,
    session_id   INT NOT NULL REFERENCES charging_sessions(id),
    measured_at  TIMESTAMPTZ NOT NULL,
    energy_wh    NUMERIC NOT NULL
);