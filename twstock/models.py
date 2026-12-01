"""跨層共用的資料結構（不依賴 Streamlit）。"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def as_second(ts) -> pd.Timestamp:
    """把時間戳統一成「秒」精度。

    pandas 3 讀進來的日期索引常是 datetime64[s]；拿帶微秒的 Timestamp.now() 去
    searchsorted 會因為無法無損轉換而報錯。查詢日期一律先過這個函式。
    """
    return pd.Timestamp(ts).floor("s").as_unit("s")


@dataclass(eq=False)
class Bars:
    """單一股票一段時間的 OHLCV。"""

    code: str
    dates: pd.DatetimeIndex
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    def __len__(self) -> int:
        return len(self.close)

    def slice(self, start: int, stop: int) -> "Bars":
        s = slice(start, stop)
        return Bars(
            self.code,
            self.dates[s],
            self.open[s],
            self.high[s],
            self.low[s],
            self.close[s],
            self.volume[s],
        )

    def concat(self, other: "Bars") -> "Bars":
        """把另一段接在後面（同一檔股票）。"""
        return Bars(
            self.code,
            self.dates.append(other.dates),
            np.concatenate([self.open, other.open]),
            np.concatenate([self.high, other.high]),
            np.concatenate([self.low, other.low]),
            np.concatenate([self.close, other.close]),
            np.concatenate([self.volume, other.volume]),
        )

    def labels(self, fmt: str = "%m/%d") -> list[str]:
        return self.dates.strftime(fmt).tolist()

    @property
    def change_pct(self) -> float:
        """區間漲跌幅（最後一根收盤 / 第一根收盤 - 1）。"""
        if len(self) < 2 or self.close[0] == 0:
            return 0.0
        return float(self.close[-1] / self.close[0] - 1)


@dataclass(eq=False)
class Match:
    """圖形比對的一筆結果。"""

    code: str
    score: float
    bars: Bars


@dataclass(eq=False)
class KDHit:
    """KD 掃描的一筆結果（只保留最近一段 K 線與 KD 線）。"""

    code: str
    k: float
    d: float
    bars: Bars
    k_line: np.ndarray
    d_line: np.ndarray

    @property
    def diff(self) -> float:
        return self.k - self.d

    @property
    def abs_diff(self) -> float:
        return abs(self.diff)
