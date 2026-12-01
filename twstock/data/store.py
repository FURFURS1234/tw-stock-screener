"""資料庫讀取（純 pandas，不依賴 Streamlit，方便測試）。"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from twstock.config import ALL_INDUSTRIES
from twstock.models import Bars, as_second

log = logging.getLogger(__name__)


FIELDS = ("Open", "High", "Low", "Close", "Volume")


class Database:
    """包住 yfinance 下載出來的 MultiIndex DataFrame（欄位為 價格欄 × 股票代號）。

    建構時就把每個價格欄拆成一個 (日期 × 股票) 的 numpy 陣列。原本每取一檔股票
    都要從 1 萬欄的 DataFrame 切一次，掃描全市場要好幾分鐘；拆開後是陣列切片。
    """

    def __init__(self, frame: pd.DataFrame):
        if not isinstance(frame.columns, pd.MultiIndex):
            raise ValueError("資料庫欄位必須是 MultiIndex（價格欄 × 股票代號）")

        first_level = frame.columns.get_level_values(0).unique()
        ticker_first = "Close" not in first_level
        if ticker_first:  # 統一成 (價格欄, 股票代號)
            frame = frame.swaplevel(axis=1)

        self._index = pd.to_datetime(frame.index).tz_localize(None)
        tickers = frame.columns.get_level_values(1).unique()
        # '2330.TW' -> '2330'
        self._cols = {str(t).split(".")[0].strip(): i for i, t in enumerate(tickers)}
        # 每個價格欄一個 (T, N) 陣列；用 Fortran 順序，讓「取一檔股票」是連續記憶體
        self._values = {
            f: np.asfortranarray(frame[f].reindex(columns=tickers).to_numpy(dtype=float))
            for f in FIELDS
            if f in frame.columns.get_level_values(0)
        }
        missing = {"Close"} - self._values.keys()
        if missing:
            raise ValueError(f"資料庫缺少必要欄位：{sorted(missing)}")

    @property
    def codes(self) -> list[str]:
        return list(self._cols)

    @property
    def latest_date(self) -> pd.Timestamp:
        return self._index.max()

    def __contains__(self, code: str) -> bool:
        return code in self._cols

    def bars(self, code: str, start=None, end=None) -> Bars | None:
        """取單一股票的 OHLCV；代號不存在或區間內沒有收盤價時回傳 None。"""
        col = self._cols.get(code)
        if col is None:
            return None

        lo = 0 if start is None else int(self._index.searchsorted(as_second(start), side="left"))
        hi = len(self._index) if end is None else int(self._index.searchsorted(as_second(end), side="right"))

        close = self._values["Close"][lo:hi, col]
        valid = ~np.isnan(close)
        if not valid.any():
            return None

        def column(name: str, fill_zero: bool = False) -> np.ndarray:
            arr = self._values.get(name)
            if arr is None:  # 資料庫沒有這個欄位：以收盤價（或 0）代替
                return np.zeros(valid.sum()) if fill_zero else close[valid]
            s = pd.Series(arr[lo:hi, col][valid])
            return s.fillna(0).to_numpy() if fill_zero else s.ffill().bfill().to_numpy()

        return Bars(
            code=code,
            dates=self._index[lo:hi][valid],
            open=column("Open"),
            high=column("High"),
            low=column("Low"),
            close=close[valid],
            volume=column("Volume", fill_zero=True),
        )


def load_database(path: Path) -> Database | None:
    if not path.exists():
        return None
    return Database(pd.read_pickle(path))


@dataclass
class Universe:
    """股票名稱與產業對照（來自 tw_stock_all_merged.csv）。"""

    names: dict[str, str] = field(default_factory=dict)
    industry_of: dict[str, str] = field(default_factory=dict)
    problem: str = ""  # 讀不到或格式不對時的說明，介面會顯示出來

    def name(self, code: str) -> str:
        return self.names.get(code, "")

    def industry_options(self) -> list[str]:
        return [ALL_INDUSTRIES] + sorted(set(self.industry_of.values()))

    def codes(self, db: Database, industry: str = ALL_INDUSTRIES) -> list[str]:
        if industry == ALL_INDUSTRIES or not self.industry_of:
            return db.codes
        return [c for c in db.codes if self.industry_of.get(c) == industry]


def load_universe(path: Path) -> Universe:
    """讀產業對照表。找不到或格式不對時回傳空的 Universe 並附上原因（功能降級，不報錯）。"""
    if not path.exists():
        return Universe(problem=f"找不到產業對照表：{path}")

    df = None
    for encoding in ("utf-8-sig", "cp950"):  # utf-8（含 BOM）或 Excel 在中文 Windows 另存的 big5
        try:
            df = pd.read_csv(path, dtype=str, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    if df is None:
        return Universe(problem=f"無法解讀 {path.name} 的編碼，請另存為 UTF-8")

    df.columns = df.columns.str.strip()
    missing = [c for c in ("code", "name", "industry") if c not in df.columns]
    if missing:
        return Universe(problem=f"{path.name} 缺少欄位：{', '.join(missing)}（目前欄位：{', '.join(df.columns)}）")

    df["code"] = df["code"].astype(str).str.strip()
    return Universe(
        names=dict(zip(df["code"], df["name"])),
        industry_of=dict(zip(df["code"], df["industry"])),
    )
