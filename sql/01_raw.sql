/*
在 PostgreSQL 建立 YouBike 資料管線的原始資料層（Raw Layer）
*/

-- 建立 raw Schema
-- 如果 Schema 已存在，就不重複建立；Schema 想成資料庫裡的分類資料夾，用來整理不同用途的資料表；raw：Schema 的名稱
CREATE SCHEMA IF NOT EXISTS raw;

-- 建立 TDX 站點原始資料表 (raw.tdx_station 的資料表)，為了保存TDX回傳的 YouBike 站點基本資料。
-- 欄位會依據 追蹤資料來源、抓取時間、識別資料；payload是將回傳資料先打包JSON至該欄位中。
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

-- 建立索引(Index)，讓SQL查詢資料時 可更快找到需要的紀錄，且可減少讀取量。
-- 因為availability資料變動頻率較高 (租借資料)，有特定針對 raw.tdx_availability 這張資料表的 fetched_at 欄位建立索引。
-- 另外針對 fetched_at 欄位建立索引，是因後續python解析抓取時間，並將不同時間抓取的資料載入 raw.tdx_availability 可以保留同一站點在不同時間的歷史狀態，使用fetched_at 索引 可以更有效的查詢特定時間範圍的資料，方便後續分析。
CREATE INDEX IF NOT EXISTS idx_availability_fetched_at
    ON raw.tdx_availability (fetched_at);