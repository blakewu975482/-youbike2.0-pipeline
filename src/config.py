import os
from dotenv import load_dotenv

load_dotenv()

def require(name:str) -> str: # 定義require() 的函式，用來讀取環境變數，取得指定的設定值。name:str是參數name預設是字串
    value = os.getenv(name) # 讀取資料，os 是讀取環境變數，getenv()是取得指定名稱的環境變數
    if not value:
        raise RuntimeError(f"缺少環境變數 {name}，請參考 .env.example 建立 .env") # raise RuntimeError 是if裡面的其中一種指令，可以主動拋出錯誤
    return value
    
# 設定連接外部API和PostgreSQL資料庫的資訊； 當環境變數有沒有設定 程式是否仍能運作? 可以就用os.getenv，不可以就用require()去判斷
TDX_CLIENT_ID = require("TDX_CLIENT_ID")
TDX_CLIENT_SECRET = require("TDX_CLIENT_SECRET")

PG_HOST = os.getenv("PG_HOST", "localhost") # 如果環境變數 PG_HOST 有設定，就使用設定的值，如果沒有就用localhost
PG_PORT = os.getenv("PG_PORT", "5433") # os.getenv的基本語法 就是要用os.getenv(key, default=None)；Host、Port、Database，都會因為使用不同伺服器或是不同PORT等資料，讀取的設定就會跟著改變，所以才會使用os.getenv
PG_USER = require("PG_USER")
PG_PASSWORD = require("PG_PASSWORD")
PG_DATABASE = os.getenv("PG_DATABASE", "youbike")

DSN = f"postgresql://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}" # DSN的格式遵循 PostgreSQL 常用的資料庫連線 URI 格式