"""KD 指標掃描頁。"""
from __future__ import annotations

import streamlit as st

from twstock.analysis.kd import filter_by_gap, scan
from twstock.config import KD_PERIODS
from twstock.models import KDHit
from twstock.ui.components import industry_select, empty_state, page_header, paged_grid, pill, stat_row, stock_card
from twstock.ui.state import get_disk_cache, get_universe, require_db

RESULT_KEY = "kd-results"


def _scan_all(db, industry: str, period: int) -> tuple[list[KDHit], bool]:
    """掃描並快取「全部」結果；|K-D| 範圍之後在記憶體內篩選，調整範圍不必重掃。"""
    cache = get_disk_cache()
    key = f"v2_kd_{industry}_p{period}"
    hits = cache.load(key)
    if hits is not None:
        return hits, True
    hits = scan(db, get_universe().codes(db, industry), period)
    cache.save(key, hits)
    return hits, False


def _render_hit(hit: KDHit) -> None:
    above = hit.diff >= 0
    badges = (
        pill(f"K {hit.k:.1f}　D {hit.d:.1f}")
        + pill(f"差 {hit.abs_diff:.1f}")
        + pill("K 在 D 之上" if above else "K 在 D 之下", "tw-up" if above else "tw-down")
    )
    stock_card(
        scope="kd", code=hit.code, bars=hit.bars, badges_html=badges,
        height=400, kd=(hit.k_line, hit.d_line),
    )


def render() -> None:
    db = require_db()
    uni = get_universe()

    page_header("KD 掃描", "找出最新收盤時 K 值與 D 值最接近的股票，常用來觀察黃金交叉或死亡交叉前後的位置。")

    with st.container(key="panel-filters"):
        c1, c2, c3, c4 = st.columns([1.3, 1, 1, 1])
        industry = industry_select(uni, c1)
        period = c2.selectbox("KD 週期（日）", KD_PERIODS)
        gap_min = c3.number_input("|K−D| 下限", 0.0, 49.9, 0.0, 0.5)
        gap_max = c4.number_input("|K−D| 上限", 0.1, 50.0, 5.0, 0.5)

    valid = gap_min < gap_max
    if not valid:
        st.warning("下限必須小於上限。")

    if st.button("開始掃描", type="primary", disabled=not valid):
        with st.spinner("計算全市場 KD（第一次較久，之後會讀快取）…"):
            hits, from_cache = _scan_all(db, industry, period)
        st.session_state[RESULT_KEY] = {"hits": hits, "from_cache": from_cache}
        st.session_state["page-kd"] = 0

    result = st.session_state.get(RESULT_KEY)
    if result is None:
        return

    st.divider()
    # 範圍用目前的輸入值篩選，不必重新掃描
    hits = filter_by_gap(result["hits"], gap_min, gap_max) if valid else []
    stat_row(
        [
            ("符合的股票", f"{len(hits)} 檔"),
            ("|K−D| 範圍", f"{gap_min:g} ~ {gap_max:g}"),
            ("掃描股票", f"{len(result['hits']):,} 檔"),
        ]
    )
    if not hits:
        empty_state("沒有符合的股票", "調大 |K−D| 的上限，或換一個產業再試。")
        return
    paged_grid(hits, _render_hit, scope="kd", per_page=4)
