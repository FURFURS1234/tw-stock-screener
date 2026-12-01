"""KD 指標計算與全市場掃描（純函式，不依賴 Streamlit）。"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from twstock.config import MAX_STALE_DAYS
from twstock.data.store import Database
from twstock.models import KDHit

KD_INIT = 50.0  # 台灣看盤軟體慣例：K、D 的前一日值預設為 50


def _smooth(x: np.ndarray) -> np.ndarray:
    """K_t = 1/3 * x_t + 2/3 * K_{t-1}，起點為 50。"""
    seeded = np.concatenate(([KD_INIT], x))
    return pd.Series(seeded).ewm(alpha=1 / 3, adjust=False).mean().to_numpy()[1:]


def compute_kd(high: np.ndarray, low: np.ndarray, close: np.ndarray, n: int = 9):
    """回傳 (K, D)。前 n-1 個值為 NaN；n 日內最高價等於最低價時 RSV 視為 50。"""
    total = len(close)
    k = np.full(total, np.nan)
    d = np.full(total, np.nan)
    if total < n:
        return k, d

    hh = sliding_window_view(high, n).max(axis=1)
    ll = sliding_window_view(low, n).min(axis=1)
    span = hh - ll
    safe = np.where(span > 0, span, 1.0)
    rsv = np.where(span > 0, (close[n - 1 :] - ll) / safe * 100, KD_INIT)

    k_values = _smooth(rsv)
    d_values = _smooth(k_values)
    k[n - 1 :] = k_values
    d[n - 1 :] = d_values
    return k, d


def scan(
    db: Database,
    codes: Iterable[str],
    period: int = 9,
    tail: int = 60,
) -> list[KDHit]:
    """計算每檔股票最新一天的 K、D，回傳依 |K-D| 由小到大排序的結果。

    不在這裡套用 |K-D| 範圍：呼叫端先取全部結果（可快取），再用 filter_by_gap 篩選，
    這樣調整範圍不需要重新掃描。已下市、長期停牌（資料落後太多）、
    或最近 period 天完全沒有成交的股票會被排除，否則它們的 K=D=50 會永遠排在最前面。
    """
    min_date = db.latest_date - pd.Timedelta(days=MAX_STALE_DAYS)
    hits: list[KDHit] = []
    for code in codes:
        bars = db.bars(code)
        if bars is None or len(bars) < period + 10 or bars.dates[-1] < min_date:
            continue
        if bars.volume[-period:].sum() == 0:
            continue
        k, d = compute_kd(bars.high, bars.low, bars.close, period)
        if np.isnan(k[-1]) or np.isnan(d[-1]):
            continue
        lo = max(0, len(bars) - tail)
        hits.append(
            KDHit(
                code=code,
                k=float(k[-1]),
                d=float(d[-1]),
                bars=bars.slice(lo, len(bars)),
                k_line=k[lo:],
                d_line=d[lo:],
            )
        )
    hits.sort(key=lambda h: h.abs_diff)
    return hits


def filter_by_gap(hits: list[KDHit], gap_min: float, gap_max: float) -> list[KDHit]:
    return [h for h in hits if gap_min <= h.abs_diff <= gap_max]
