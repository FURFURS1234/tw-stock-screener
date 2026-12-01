import numpy as np
import pandas as pd
import pytest

from twstock.data.store import Database


def make_frame(series: dict[str, np.ndarray], start="2024-01-01") -> pd.DataFrame:
    """合成 yfinance 格式的資料（欄位為 價格欄 × 代號.TW）。"""
    n = len(next(iter(series.values())))
    idx = pd.bdate_range(start, periods=n)
    parts = {}
    for code, close in series.items():
        t = f"{code}.TW"
        parts[("Open", t)] = close * 0.995
        parts[("High", t)] = close * 1.01
        parts[("Low", t)] = close * 0.99
        parts[("Close", t)] = close
        parts[("Volume", t)] = np.full(n, 5_000_000.0)
    frame = pd.DataFrame(parts, index=idx)
    frame.columns = pd.MultiIndex.from_tuples(frame.columns)
    return frame


@pytest.fixture
def market() -> Database:
    n = 320
    x = np.arange(n)
    rng = np.random.default_rng(0)
    series = {
        "1101": 50 + 0.2 * x + rng.normal(0, 0.2, n),                 # 穩定上升
        "2002": 150 - 0.2 * x + rng.normal(0, 0.2, n),                # 穩定下跌
        "3003": 100 + 10 * np.sin(x / 8) + rng.normal(0, 0.1, n),     # 震盪
        "4004": np.full(n, 30.0),                                     # 完全平盤
    }
    return Database(make_frame(series))
