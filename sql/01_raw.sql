/*
在 PostgreSQL 建立 YouBike 資料管線的原始資料層（Raw Layer）
*/

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.tdx_station (
    source_file  text        NOT NULL,
    station_uid  text        NOT NULL,
    fetched_at   timestamptz NOT NULL,
    payload      jsonb       NOT NULL,
    loaded_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_file, station_uid)
);

CREATE TABLE IF NOT EXISTS raw.tdx_availability (
    source_file  text        NOT NULL,
    station_uid  text        NOT NULL,
    fetched_at   timestamptz NOT NULL,
    payload      jsonb       NOT NULL,
    loaded_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_file, station_uid)
);

CREATE INDEX IF NOT EXISTS idx_availability_fetched_at
    ON raw.tdx_availability (fetched_at);