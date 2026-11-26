"""負責把之前透過 API 抓取、儲存在本機的 JSON 檔案，讀取後寫入 Docker 裡面的 PostgreSQL 資料庫。"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import click
import psycopg # 連接 PostgreSQL
from psycopg.types.json import Jsonb # 	將 Python 資料轉為 JSONB 格式，然後儲存至PostgreSQL

from config import DSN # 從專案的 config.py 匯入一個叫做 DSN 的變數 (資料庫連線設定)

RAW_DIR = Path("data/raw")
# 建立一個TABLES變數，把API兩種資料回傳station & availability，分別寫入到SQL中的raw.tdx_station & raw.tdx_availability (字典結構 key: value)；另外也扮演了資料表的白名單，限制可以寫入的資料表
TABLES = {
    "station": "raw.tdx_station",
    "availability": "raw.tdx_availability",
}

# 將 Python 傳入的 YouBike 原始資料，寫入 PostgreSQL 指定的資料表；若資料已存在，則更新原有資料，避免重複新增。
# 建立一個名為 INSERT 的 Python 變數，裡面儲存一段 SQL 指令 (""" 只是讓 Python 可以方便地儲存多行 SQL)
# 會使用到 PostgreSQL 的 UPSERT 語法 (ON CONFLICT[當新增資料發生衝突時，要怎麼處理]、DO UPDATE SET[發生衝突時，改成更新資料]、EXCLUDED[代表這次原本想 INSERT、但因為衝突而沒有新增成功的那筆資料])
# {table} 是 SQL 字串中預留的替換位置，「如何把字典（Dictionary）裡的值，動態填入 SQL 字串」 的觀念；這是 SQL 範本裡的空格。它不是變數，只是一個標記，告訴 Python：「這裡等一下要填東西」。
# VALUES (%s, %s, %s, %s) 是psycopg 使用的參數佔位符，待python傳入四個值 (不是python的字串!)
INSERT = """
INSERT INTO {table} (source_file, station_uid, fetched_at, payload)
VALUES (%s, %s, %s, %s)
ON CONFLICT (source_file, station_uid)
DO UPDATE SET payload = EXCLUDED.payload,
            loaded_at = now()
"""

# 搭配上述INSERT程式，讓後續程式在重要執行階段、狀態改變或發生異常時，可以記錄執行資訊。
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
log = logging.getLogger("load")

# fetched_at 是API原始資料抓取時間，保留了完整的時間脈絡，可以針對fetched_at去做SQL排序查看，對於交通資料持續變動而言非常重要，後續可進行歷史分析、趨勢分析等
def parse_fetched_at(path: Path) -> datetime: # path 是自己取的參數名；Path 是從 pathlib 引入的類別 (Class)  (Python 的路徑處理工具，可以方便地操作檔案和資料夾)，從而告知讀取的人，這個參數預期是Path類型；datetime預期回傳時間物件
    """從檔名還原抓取時間，例如 20261014T114723Z.json""" # 是要描述某個函式，通常會放在def下面，說明函式內容的敘述
    return datetime.strptime(path.stem, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) # datetime.strptime(字串, 日期格式) 是 把字串轉換成日期時間物件(datetime)；stem 是python pathlib.Path的屬性，取得檔名但不包含附檔名

# 用來指定載入哪一天的資料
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
@click.option( # 指定日期，不填則載入全部日期 (以防止當資料量較大時，可有效控制資料範圍)
    "--dt", # --dt 自己定義的命令列選項 (也對應fetch中的dt)
    default=None, # 如果使用者沒有輸入 --dt，就使用 None
    help="只載入某一天（YYYY-MM-DD），省略則載入全部"
)
# Click 用來修飾 main() 函式 透過命令列輸入參數，main() 根據參數尋找對應的 JSON 檔案，再透過 parse_fetched_at() 解析檔名中的抓取時間，讀取 JSON 資料後 寫入SQL中
def main(dataset: str, city: str, dt: str | None) -> None: # str | None 可是字串，也可以是 None
    table = TABLES[dataset] # 根據使用者選擇的 dataset，從 TABLES 字典中找到對應的資料表名稱，並存進 table 變數

    search_dir = RAW_DIR / dataset / f"city={city}" # fetch.py已抓取並儲存資料(JSON 檔)，load.py則是將下載的檔案載入到SQL，所以必須知道JSON 檔案放在哪裡
    if dt:
        search_dir = search_dir / f"dt={dt}" # 如果使用者有指定日期，就再加上日期資料夾

    files = sorted(search_dir.rglob("*.json")) # 搜尋指定資料夾及其子資料夾內所有 JSON 檔案 (rglob()：搜尋目前資料夾及所有子資料夾中的符合條件的檔案)；*：代表任意長度的檔名字元
    if not files:
        raise SystemExit(
            f"在{search_dir} 找不到任何 JSON 檔"
            "請確認已執行過 fetch.py，且 --dataset / --city / --dt 拼法正確"
        )

    log.info("準備載入 %d 個檔案到 %s", len(files), table)
    total = 0 # 初始化計數器 (因為程式還沒開始讀取 JSON，所以目前載入的資料筆數是 0，搭配後續寫入SQL的計算資料筆數)

    with psycopg.connect(DSN) as conn: # 建立PostgreSQL 資料庫連線；with：管理資料庫連線，離開區塊時會自動結束連線。
        for path in files: # 從 files 裡面，一次取出一個檔案路徑，暫時命名為 path (使用for迴圈)
            fetched_at = parse_fetched_at(path) # 呼叫parse_fetched_at() 函式，將檔案名稱進行解析並存入fetched_at
            records = json.loads(path.read_text(encoding="utf-8")) # path.read_text 是讀取JSON檔案內容；json.loads()：將 JSON 文字轉換成 Python 資料結構型態 (變成python的List和Dictionary)
# 逐一讀取 records 裡面的每筆資料，將需要的欄位整理成一組 Tuple，最後全部放進 rows 這個 List，為了整理符合同SQL四個欄位順序並準備寫入資料庫
# 表明稱使用 .format()，替換資料表名稱，例如 {table} 替換成 raw.tdx_station，此為字串，使用.format，資料庫就能正確辨識資料表；另外使用TABLES 是自己定義資料表白名單 + %s 負責安全傳遞實際資料值，可防止SQL Injection
            rows = [ # Python 的 Tuple 只需要提供資料值，不需要再寫上 SQL 欄位名稱
                    (str(path), record["StationUID"], fetched_at, Jsonb(record)) # path是path的物件，故必須轉換為字串；record是要在records迴圈中，取得那筆資料的 StationUID 欄位；Jsonb是是 PostgreSQL 的 JSONB 資料型態對應工具，相較JSON 則更適合做後續查詢及操作，並寫入到SQL中的payload欄位。
                    for record in records
                ]

            with conn.cursor() as cur: # 建立資料庫操作游標，並命名為cur
                cur.executemany(INSERT.format(table=table), rows) # executemany() 一次執行多筆 SQL 資料寫入；使用.format()替換資料表名稱；table=table 第一個是指對應字串的{table} 第二個是python變數table值
            conn.commit() # 每個檔案載入後，就直接commit，以防止全部跑完 其中有壞掉的情況 (管線設計)

            total += len(rows)
            log.info("%s → %d 筆", path.name, len(rows))
    
    log.info("完成，共處理 %d 筆", total) # logging模組類似 C 語言 printf的格式化方式，故可以辨識整數格式的佔位符

if __name__ == "__main__":
    main()