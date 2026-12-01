"""夏普值計算與全市場排名（純函式，不依賴 Streamlit）。

限制（README 也有說明）：
- 股票池是「目前仍在資料庫的股票」，已下市者不在內，排名有倖存者偏差。
- 年化報酬 = 每期平均報酬 × 一年期數（算術年化）；波動 = 期間標準差 × √一年期數。
- 區間短、頻率低（例如月頻只有幾個點）時，夏普值的估計誤差很大。
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from twstock.data.store import Database

# 頻率 → (pandas 重採樣規則, 一年期數)；日頻不重採樣
FREQUENCIES: dict[str, tuple[str | None, int]] = {
    "日": (None, 252),
    "周": ("W-FRI", 52),
    "月": ("ME", 12),
}


@dataclass(frozen=True)
class SharpeStats:
    ann_return: float
    ann_vol: float
    sharpe: float
    last_price: float
    n_obs: int


def _resample(ts: pd.Series, rule: str) -> pd.Series:
    try:
        return ts.resample(rule).last()
    except ValueError:  # pandas < 2.2 不認得 "ME"
        return ts.resample("M").last()


def compute_sharpe(
    dates,
    prices,
    freq: str = "日",
    risk_free_rate: float = 0.02,
    min_obs: int = 3,
) -> SharpeStats | None:
    """報酬期數少於 min_obs 時回傳 None。波動為 0 時夏普值定為 0。"""
    rule, periods = FREQUENCIES[freq]
    series = pd.Series(np.asarray(prices, dtype=float), index=pd.to_datetime(dates))
    if rule is not None:
        series = _resample(series, rule)
    series = series.dropna()
    returns = series.pct_change().dropna()
    if len(returns) < min_obs:
        return None

    ann_return = float(returns.mean() * periods)
    ann_vol = float(returns.std() * np.sqrt(periods))
    sharpe = 0.0 if ann_vol < 1e-12 else (ann_return - risk_free_rate) / ann_vol
    return SharpeStats(ann_return, ann_vol, sharpe, float(series.iloc[-1]), len(returns))


COLUMNS = ["代號", "名稱", "夏普值", "年化報酬率 (%)", "年化波動率 (%)", "期末收盤價", "樣本數"]


def rank(
    db: Database,
    codes: Iterable[str],
    names: Mapping[str, str],
    start,
    end,
    freq: str = "日",
    risk_free_rate: float = 0.02,
    progress: Callable[[int, int], None] | None = None,
) -> pd.DataFrame:
    """回傳依夏普值由高到低排序的表格，索引為名次（從 1 開始）。"""
    codes = list(codes)
    rows = []
    for i, code in enumerate(codes):
        if progress is not None:
            progress(i, len(codes))
        bars = db.bars(code, start, end)
        if bars is None or len(bars) < 10:
            continue
        stats = compute_sharpe(bars.dates, bars.close, freq, risk_free_rate)
        if stats is None:
            continue
        rows.append(
            [
                code,
                names.get(code, ""),
                round(stats.sharpe, 3),
                round(stats.ann_return * 100, 2),
                round(stats.ann_vol * 100, 2),
                round(stats.last_price, 2),
                stats.n_obs,
            ]
        )
    frame = pd.DataFrame(rows, columns=COLUMNS)
    frame = frame.sort_values("夏普值", ascending=False).reset_index(drop=True)
    frame.index = frame.index + 1
    frame.index.name = "名次"
    return frame
