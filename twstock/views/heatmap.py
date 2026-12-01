"""產業熱力圖頁：方塊大小 = 成交金額，顏色 = 日 / 周 / 月漲跌幅。"""
from __future__ import annotations

import streamlit as st

from twstock.analysis.heatmap import PERIODS, industry_summary, period_changes
from twstock.ui.charts import heat_treemap
from twstock.ui.components import empty_state, industry_select, page_header, stat_row
from twstock.ui.state import get_universe, require_db

NON_STOCK = ("ETF/REITs", "債券ETF")
SCALES = {"日": 0.05, "周": 0.10, "月": 0.20}  # 顏色最深所對應的漲跌幅


@st.cache_data(show_spinner="計算漲跌幅…", max_entries=6)
def _table(db_mtime: float, info_mtime: float, period: str, include_funds: bool, industry: str):
    from twstock.ui.state import get_db

    db, uni = get_db(), get_universe()
    codes = [c for c in uni.codes(db, industry) if include_funds or industry in NON_STOCK or uni.industry_of.get(c) not in NON_STOCK]
    return period_changes(db, codes, uni.names, uni.industry_of, period)


def render() -> None:
    from twstock.config import DB_PATH, INFO_PATH

    db = require_db()
    uni = get_universe()
    page_header("產業熱力圖", "方塊越大代表成交金額越高。紅色上漲、綠色下跌，顏色越深漲跌越大。")

    with st.container(key="panel-filters"):
        c1, c2, c3, c4 = st.columns([1.2, 1, 1.2, 1.2])
        industry = industry_select(uni, c1)
        period = c2.radio("期間", list(PERIODS), horizontal=True)
        top_n = c3.slider("顯示成交金額前幾檔", 50, 800, 300, 50)
        include_funds = c4.checkbox("包含 ETF / 債券 ETF", value=False)

    table = _table(DB_PATH.stat().st_mtime, INFO_PATH.stat().st_mtime if INFO_PATH.exists() else 0.0, period, include_funds, industry)
    if table.empty:
        empty_state("沒有可計算的股票", "資料庫的交易日數不足，或所有股票都已停牌。")
        return
    shown = table.nlargest(top_n, "turnover")
    summary = industry_summary(shown)

    up, down = int((shown.change_pct > 0).sum()), int((shown.change_pct < 0).sum())
    stat_row([
        ("上漲", f"{up} 檔"), ("下跌", f"{down} 檔"),
        ("資料日期", f"{db.latest_date:%Y-%m-%d}"), ("產業數", f"{len(summary)}"),
    ])
    st.plotly_chart(heat_treemap(shown, summary, SCALES[period]), width="stretch", key="heat-treemap")
    st.caption("方塊大小用區間平均成交金額（資料庫沒有市值）。點產業方塊可以放大，點上方空白處返回。")

    left, right = st.columns(2)
    cols = {"code": "代號", "name": "名稱", "industry": "產業", "close": "收盤價", "change_pct": "漲跌幅"}
    cfg = {"漲跌幅": st.column_config.NumberColumn(format="percent"), "收盤價": st.column_config.NumberColumn(format="%.2f")}
    for col, title, frame in ((left, "漲幅前 10", shown.nlargest(10, "change_pct")),
                              (right, "跌幅前 10", shown.nsmallest(10, "change_pct"))):
        with col:
            st.markdown(f"**{title}**")
            st.dataframe(frame[list(cols)].rename(columns=cols), hide_index=True, width="stretch", column_config=cfg)
