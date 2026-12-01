"""個股詳細資料：以對話框顯示近一年 K 線與 KD。"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from twstock.analysis.kd import compute_kd
from twstock.config import earning_call_url, goodinfo_url
from twstock.ui.charts import candle_figure
from twstock.ui.state import get_db, get_universe


def open_detail(code: str) -> None:
    from twstock.ui.components import stat_row

    name = get_universe().name(code)

    @st.dialog(f"{code} {name}".strip(), width="large")
    def _dialog() -> None:
        db = get_db()
        bars = db.bars(code, pd.Timestamp.now() - pd.DateOffset(years=1)) if db else None
        if bars is None:
            st.error("資料庫裡沒有這檔股票近一年的資料。")
            return

        stat_row(
            [
                ("最新收盤", f"{bars.close[-1]:,.2f}"),
                ("近一年漲跌", f"{bars.change_pct:+.1%}"),
                ("區間最高", f"{bars.high.max():,.2f}"),
                ("區間最低", f"{bars.low.min():,.2f}"),
            ]
        )
        k, d = compute_kd(bars.high, bars.low, bars.close, 9)
        st.plotly_chart(
            candle_figure(bars, height=560, kd=(k, d), label_fmt="%y/%m/%d"),
            width="stretch",
            key=f"detail-chart-{code}",
        )
        c1, c2, _ = st.columns([1, 1, 2])
        c1.link_button("基本面", goodinfo_url(code), width="stretch")
        c2.link_button("法說會", earning_call_url(code), width="stretch")

    _dialog()

