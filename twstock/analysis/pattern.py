"""圖形比對：把手繪/圖片轉成走勢向量，與全市場滑動視窗做 Pearson 相關比對。

比對只使用「收盤價」。每個視窗先 z-score 標準化，相關係數 = 兩向量內積 / 視窗長度，
因此整個搜尋是一次矩陣乘法，不需要逐檔迴圈。
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from twstock.config import LOOKBACK_DAYS, TREND_MA_PERIODS, WINDOW_STEP
from twstock.data.store import Database
from twstock.models import Bars, Match, as_second


class Trend(str, Enum):
    ALL = "all"
    BULL = "bull"  # 收盤價站上所有均線
    BEAR = "bear"  # 收盤價跌破所有均線


# ── 圖片 → 走勢向量 ────────────────────────────────────────
def image_to_pattern(img: np.ndarray | None, length: int) -> np.ndarray | None:
    """把畫布或圖片轉成長度為 length、範圍 0~1 的走勢向量。找不到筆跡時回傳 None。

    作法：二值化取出筆跡像素 → 每個 x 欄取筆跡 y 的平均 → 以實際 x 座標線性內插到 length 點。
    """
    if img is None or img.ndim != 3:
        return None
    img = img.astype(np.uint8)
    conversion = cv2.COLOR_RGBA2GRAY if img.shape[2] == 4 else cv2.COLOR_RGB2GRAY
    gray = cv2.cvtColor(img, conversion)
    if gray.mean() > 127:  # 淺色背景：反相，讓筆跡變成亮點
        gray = cv2.bitwise_not(gray)
    _, mask = cv2.threshold(gray, 30, 255, cv2.THRESH_BINARY)

    ys, xs = np.nonzero(mask)
    if len(xs) < 10:
        return None

    counts = np.bincount(xs)
    sums = np.bincount(xs, weights=ys)
    columns = np.flatnonzero(counts)
    if len(columns) < 2:
        return None
    height = -(sums[columns] / counts[columns])  # 影像座標 y 向下，取負號讓「高」代表高價

    grid = np.linspace(columns[0], columns[-1], length)
    pattern = np.interp(grid, columns, height)
    return (pattern - pattern.min()) / (np.ptp(pattern) + 1e-9)


def fit_overlay(pattern: np.ndarray, close: np.ndarray) -> np.ndarray:
    """把 0~1 的走勢向量以最小平方法縮放到 close 的價格範圍，供疊圖比較。

    Pearson 相關對平移與縮放不敏感，所以這條線就是「相關係數眼中的最佳對齊」。
    """
    slope, intercept = np.polyfit(pattern, close, 1)
    return slope * pattern + intercept


# ── 建立視窗索引 ───────────────────────────────────────────
@dataclass(eq=False)
class WindowIndex:
    matrix: np.ndarray          # (N, window) float32，每列已 z-score
    codes: np.ndarray           # (N,) 該視窗所屬股票
    starts: np.ndarray          # (N,) 視窗起點在 bars[code] 內的位置
    bars: dict[str, Bars]       # 每檔股票的 K 線（含往前多取的均線暖機資料）
    window: int

    @property
    def n_windows(self) -> int:
        return len(self.codes)

    @property
    def n_stocks(self) -> int:
        return len(self.bars)


def build_windows(
    db: Database,
    codes: Iterable[str],
    start,
    end,
    window: int,
    step: int = WINDOW_STEP,
    lookback_days: int = LOOKBACK_DAYS,
) -> WindowIndex | None:
    """在 [start, end] 內，每檔股票每隔 step 個交易日取一個長度 window 的視窗。

    資料會往前多取 lookback_days 天，只用來計算均線，視窗本身仍落在 [start, end] 內。
    """
    t_start, t_end = as_second(start), as_second(end)
    fetch_from = t_start - pd.Timedelta(days=lookback_days)

    rows, code_col, start_col, store = [], [], [], {}
    for code in codes:
        bars = db.bars(code, fetch_from, t_end)
        if bars is None:
            continue
        first = int(bars.dates.searchsorted(t_start))
        n_windows = len(bars) - window + 1
        if n_windows <= first:
            continue

        wins = sliding_window_view(bars.close, window)[first::step]
        mean = wins.mean(axis=1, keepdims=True)
        std = wins.std(axis=1, keepdims=True)
        ok = std[:, 0] > 1e-9 + 1e-6 * np.abs(mean[:, 0])  # 排除幾乎平盤的視窗
        if not ok.any():
            continue

        z = ((wins - mean) / np.where(std > 0, std, 1.0))[ok].astype(np.float32)
        starts = np.arange(first, n_windows, step)[ok]
        rows.append(z)
        code_col.extend([code] * len(starts))
        start_col.append(starts)
        store[code] = bars

    if not rows:
        return None
    return WindowIndex(
        matrix=np.vstack(rows),
        codes=np.array(code_col),
        starts=np.concatenate(start_col).astype(np.int32),
        bars=store,
        window=window,
    )


# ── 搜尋 ──────────────────────────────────────────────────
def _trend_ok(close: np.ndarray, end: int, trend: Trend, periods=TREND_MA_PERIODS) -> bool:
    if trend is Trend.ALL:
        return True
    if end < max(periods):  # 資料不足以計算最長均線
        return False
    price = close[end - 1]
    averages = [close[end - p : end].mean() for p in periods]
    if trend is Trend.BULL:
        return all(price > ma for ma in averages)
    return all(price < ma for ma in averages)


def _correlations(index: WindowIndex, pattern: np.ndarray) -> np.ndarray | None:
    if len(pattern) != index.window:
        raise ValueError(f"圖形長度 {len(pattern)} 與視窗長度 {index.window} 不符")
    std = pattern.std()
    if std < 1e-9:  # 完全平的圖形沒有「形狀」可比對
        return None
    zp = ((pattern - pattern.mean()) / std).astype(np.float32)
    return index.matrix @ zp / index.window


def best_score(index: WindowIndex, pattern: np.ndarray) -> float | None:
    """全市場最接近的視窗相似度（不看門檻與趨勢）。沒有結果時用來告訴使用者差多少。"""
    corr = _correlations(index, pattern)
    return None if corr is None else float(corr.max())


def search(
    index: WindowIndex,
    pattern: np.ndarray,
    threshold: float = 0.85,
    trend: Trend = Trend.ALL,
) -> list[Match]:
    """回傳相關係數高於門檻的結果，每檔股票只保留最相似的一個視窗，依分數由高到低。"""
    corr = _correlations(index, pattern)
    if corr is None:
        return []
    hit = np.flatnonzero(corr > threshold)
    hit = hit[np.argsort(-corr[hit])]

    seen: set[str] = set()
    matches: list[Match] = []
    for i in hit:
        code = str(index.codes[i])
        if code in seen:
            continue
        bars = index.bars[code]
        begin = int(index.starts[i])
        end = begin + index.window
        if not _trend_ok(bars.close, end, trend):
            continue
        seen.add(code)
        matches.append(Match(code=code, score=float(corr[i]), bars=bars.slice(begin, end)))
    return matches
