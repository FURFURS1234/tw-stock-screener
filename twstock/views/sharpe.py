"""夏普值排行頁。"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from twstock.analysis.sharpe import FREQUENCIES, rank
from twstock.ui.components import industry_select, empty_state, page_header, stat_row
from twstock.ui.state import get_universe, require_db

RESULT_KEY = "sharpe-results"
PERIODS = ("今年", "近 1 年", "近 3 年")


def _period_start(period: str, today: pd.Timestamp) -> pd.Timestamp:
    if period == "今年":
        return pd.Timestamp(year=today.year, month=1, day=1)
    return today - pd.DateOffset(years=1 if period == "近 1 年" else 3)


def render() -> None:
    db = require_db()
    uni = get_universe()

    page_header("夏普值排行", "比較每檔股票承擔一單位風險換到多少報酬。由高到低排名，可下載成 CSV。")

    with st.container(key="panel-filters"):
        c1, c2, c3, c4 = st.columns(4)
        industry = industry_select(uni, c1)
        period = c2.selectbox("期間", PERIODS, index=1)
        freq = c3.selectbox("資料頻率", list(FREQUENCIES))
        rf = c4.number_input("無風險利率 (%)", 0.0, 20.0, 2.0, 0.1) / 100

    if st.button("開始計算", type="primary"):
        today = pd.Timestamp.now().normalize()
        bar = st.progress(0.0, text="計算中…")
        step_size = 25

        def on_progress(i: int, total: int) -> None:
            if i % step_size == 0:
                bar.progress(i / max(total, 1), text=f"計算中… {i} / {total}")

        table = rank(
            db, uni.codes(db, industry), uni.names,
            _period_start(period, today), today, freq, rf, on_progress,
        )
        bar.empty()
        st.session_state[RESULT_KEY] = {
            "table": table, "industry": industry, "period": period, "freq": freq,
        }

    result = st.session_state.get(RESULT_KEY)
    if result is None:
        return

    st.divider()
    table: pd.DataFrame = result["table"]
    if table.empty:
        empty_state("這個區間沒有足夠資料", "換一個較長的期間或較高的資料頻率再試。")
        return

    stat_row(
        [
            ("計算完成", f"{len(table):,} 檔"),
            ("夏普值中位數", f"{table['夏普值'].median():.2f}"),
            ("最高夏普值", f"{table['夏普值'].max():.2f}"),
        ]
    )
    st.dataframe(
        table,
        width="stretch",
        height=560,
        column_config={
            "夏普值": st.column_config.NumberColumn(format="%.3f"),
            "年化報酬率 (%)": st.column_config.NumberColumn(format="%.2f"),
            "年化波動率 (%)": st.column_config.NumberColumn(format="%.2f"),
            "期末收盤價": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    st.download_button(
        "下載 CSV",
        table.to_csv().encode("utf-8-sig"),  # utf-8-sig：Excel 開啟中文不會亂碼
        file_name=f"sharpe_{result['industry']}_{result['period']}_{result['freq']}.csv",
        mime="text/csv",
    )
    st.caption(
        "股票池只含目前仍在資料庫的股票，已下市者不在內（倖存者偏差）。"
        "區間短、頻率低時樣本很少，夏普值的誤差會很大。"
    )
