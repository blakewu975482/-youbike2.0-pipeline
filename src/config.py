"""管理專案環境變數，設定 TDX API 認證資訊及 PostgreSQL 資料庫連線參數。"""

import os
from dotenv import load_dotenv

load_dotenv()

def require(name:str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"缺少環境變數 {name}，請參考 .env.example 建立 .env")
    return value
    
TDX_CLIENT_ID = require("TDX_CLIENT_ID")
TDX_CLIENT_SECRET = require("TDX_CLIENT_SECRET")

PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = os.getenv("PG_PORT", "5433")
PG_USER = require("PG_USER")
PG_PASSWORD = require("PG_PASSWORD")
PG_DATABASE = os.getenv("PG_DATABASE", "youbike")

DSN = f"postgresql://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}"