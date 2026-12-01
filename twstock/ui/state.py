"""Streamlit 資源快取：資料庫、產業對照、磁碟快取。

資料庫以檔案修改時間當快取鍵，所以跑完更新腳本後，重新整理頁面就會讀到新資料，
不需要重啟 Streamlit。
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from twstock.config import CACHE_DIR, DB_PATH, INFO_PATH
from twstock.data.cache import DiskCache
from twstock.data.store import Database, Universe, load_database, load_universe


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


@st.cache_resource(max_entries=1, show_spinner="載入資料庫…")
def _load_db(path: str, mtime: float) -> Database | None:  # mtime 只用來讓快取失效
    return load_database(Path(path))


@st.cache_resource(max_entries=1)
def _load_universe(path: str, mtime: float) -> Universe:
    return load_universe(Path(path))


@st.cache_resource
def get_disk_cache() -> DiskCache:
    return DiskCache(CACHE_DIR, depends_on=DB_PATH)


def get_db() -> Database | None:
    return _load_db(str(DB_PATH), _mtime(DB_PATH))


def get_universe() -> Universe:
    return _load_universe(str(INFO_PATH), _mtime(INFO_PATH))


def require_db() -> Database:
    """取得資料庫；找不到時顯示說明並中止這一頁。"""
    from twstock.ui.components import empty_state

    db = get_db()
    if db is None:
        empty_state(
            "還沒有資料庫",
            f"請先在終端機執行 <code>python -m twstock.data.updater</code> 下載資料，"
            f"檔案會存到 <code>{DB_PATH}</code>。已經有資料夾的話，"
            "設定環境變數 <code>TWSTOCK_DATA_DIR</code> 指向它即可。",
        )
        st.stop()
    return db
