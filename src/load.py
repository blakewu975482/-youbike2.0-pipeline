"""負責把之前透過 API 抓取、儲存在本機的 JSON 檔案，讀取後寫入 Docker 裡面的 PostgreSQL 資料庫。"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import click
import psycopg
from psycopg.types.json import Jsonb

from config import DSN

RAW_DIR = Path("data/raw")
TABLES = {
    "station": "raw.tdx_station",
    "availability": "raw.tdx_availability",
}

INSERT = """
INSERT INTO {table} (source_file, station_uid, fetched_at, payload)
VALUES (%s, %s, %s, %s)
ON CONFLICT (source_file, station_uid)
DO UPDATE SET payload = EXCLUDED.payload,
            loaded_at = now()
"""

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
log = logging.getLogger("load")

def parse_fetched_at(path: Path) -> datetime:
    """從檔名還原抓取時間，例如 20261014T114723Z.json"""
    return datetime.strptime(path.stem, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)

@click.command()
@click.option(
    "--dataset",
    type=click.Choice(list(TABLES)),
    required=True
)
@click.option(
    "--city",
    default="Taichung",
    show_default=True
)
@click.option(
    "--dt",
    default=None,
    help="只載入某一天（YYYY-MM-DD），省略則載入全部"
)

def main(dataset: str, city: str, dt: str | None) -> None:
    table = TABLES[dataset]

    search_dir = RAW_DIR / dataset / f"city={city}"
    if dt:
        search_dir = search_dir / f"dt={dt}"

    files = sorted(search_dir.rglob("*.json"))
    if not files:
        raise SystemExit(
            f"在{search_dir} 找不到任何 JSON 檔"
            "請確認已執行過 fetch.py，且 --dataset / --city / --dt 拼法正確"
        )

    log.info("準備載入 %d 個檔案到 %s", len(files), table)
    total = 0

    with psycopg.connect(DSN) as conn:
        for path in files:
            fetched_at = parse_fetched_at(path)
            records = json.loads(path.read_text(encoding="utf-8"))

            rows = [
                    (str(path), record["StationUID"], fetched_at, Jsonb(record))
                    for record in records
                ]

            with conn.cursor() as cur:
                cur.executemany(INSERT.format(table=table), rows)
            conn.commit()

            total += len(rows)
            log.info("%s → %d 筆", path.name, len(rows))
    
    log.info("完成，共處理 %d 筆", total)

if __name__ == "__main__":
    main()