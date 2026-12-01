"""產業熱力圖的資料：每檔股票在「日 / 周 / 月」內的漲跌幅與成交金額（純函式）。

「日」= 最新收盤對前一個交易日；「周」= 對 5 個交易日前；「月」= 對 21 個交易日前。
方塊大小用區間內的平均成交金額（收盤價 × 成交量），因為資料庫沒有市值。
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from twstock.config import MAX_STALE_DAYS
from twstock.data.store import Database

PERIODS: dict[str, int] = {"日": 1, "周": 5, "月": 21}
COLUMNS = ["code", "name", "industry", "close", "change_pct", "turnover"]


def period_changes(
    db: Database,
    codes: Sequence[str],
    names: Mapping[str, str],
    industry_of: Mapping[str, str],
    period: str,
) -> pd.DataFrame:
    """回傳每檔股票的漲跌幅（小數，0.05 = +5%）。停牌、資料不足、前收為 0 的股票略過。"""
    n = PERIODS[period]
    start = db.latest_date - pd.Timedelta(days=n * 2 + 14)  # 往前多取，確保足夠交易日
    rows = []
    for code in codes:
        bars = db.bars(code, start)
        if bars is None or len(bars) <= n:
            continue
        if (db.latest_date - bars.dates[-1]).days > MAX_STALE_DAYS:
            continue
        base, last = float(bars.close[-n - 1]), float(bars.close[-1])
        if base <= 0:
            continue
        turnover = float(np.mean(bars.close[-n:] * bars.volume[-n:]))
        if turnover <= 0:
            continue
        rows.append((code, names.get(code, code), industry_of.get(code, "其他"), last, last / base - 1, turnover))
    return pd.DataFrame(rows, columns=COLUMNS)


def industry_summary(table: pd.DataFrame) -> pd.DataFrame:
    """各產業以成交金額加權的平均漲跌幅。"""
    if table.empty:
        return pd.DataFrame(columns=["industry", "change_pct", "turnover", "count"])
    grouped = table.groupby("industry")
    out = pd.DataFrame(
        {
            "change_pct": grouped.apply(lambda g: np.average(g["change_pct"], weights=g["turnover"]), include_groups=False),
            "turnover": grouped["turnover"].sum(),
            "count": grouped.size(),
        }
    )
    return out.sort_values("turnover", ascending=False).reset_index()
