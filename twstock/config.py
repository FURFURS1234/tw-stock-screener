"""路徑與全域常數。

路徑預設都在專案資料夾內；要沿用舊資料夾（例如 C:\\stock）時，
設定環境變數即可，不必改程式：

    TWSTOCK_DATA_DIR    資料庫、產業對照表、快取所在資料夾（預設 ./data）
    TWSTOCK_PRESET_DIR  預設線圖（png）資料夾（預設 ./assets/patterns）
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env_path(name: str, default: Path) -> Path:
    value = os.getenv(name)
    return Path(value).expanduser() if value else default


DATA_DIR = _env_path("TWSTOCK_DATA_DIR", ROOT / "data")
DB_PATH = DATA_DIR / "taiwan_stocks_data.pkl"
ASSETS_DIR = ROOT / "assets"
# 產業對照表：資料夾內有自己的版本就用它，否則用隨專案附的 assets/ 版本
INFO_PATH = (
    DATA_DIR / "tw_stock_all_merged.csv"
    if (DATA_DIR / "tw_stock_all_merged.csv").exists()
    else ASSETS_DIR / "tw_stock_all_merged.csv"
)
CACHE_DIR = DATA_DIR / "cache"
PRESET_DIR = _env_path("TWSTOCK_PRESET_DIR", ROOT / "assets" / "patterns")

# ── 分析參數 ──────────────────────────────────────────────
KD_PERIODS = (9, 14, 5)
TREND_MA_PERIODS = (20, 60, 100)  # 多空趨勢判斷用的均線
WINDOW_STEP = 2                   # 圖形比對時，視窗每隔幾個交易日取一個
LOOKBACK_DAYS = 160               # 為了算 100 日均線，往前多取的日曆天數
MAX_STALE_DAYS = 7                # 最新一筆資料落後資料庫多少天就視為停牌/下市

ALL_INDUSTRIES = "全部"


def goodinfo_url(code: str) -> str:
    return f"https://goodinfo.tw/tw/StockDetail.asp?STOCK_ID={code}"


def earning_call_url(code: str) -> str:
    return f"https://poorstock.com/earningcall/{code}"
