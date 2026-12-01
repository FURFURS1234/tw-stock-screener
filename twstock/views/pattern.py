"""圖形比對頁。"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import streamlit as st
from PIL import Image

from twstock.analysis.pattern import (
    Trend, best_score, build_windows, fit_overlay, image_to_pattern, search,
)
from twstock.config import PRESET_DIR, WINDOW_STEP
from twstock.models import Match
from twstock.ui.charts import pattern_preview
from twstock.ui.components import (
    industry_select, change_pill, empty_state, page_header, paged_grid, pill, stat_row, stock_card,
)
from twstock.ui.state import get_disk_cache, get_universe, require_db

RESULT_KEY = "pattern-results"
SOURCES = ("手繪", "預設圖形", "上傳圖片")
TREND_LABELS = {
    Trend.ALL: "不限",
    Trend.BULL: "多頭（站上 20/60/100 日均線）",
    Trend.BEAR: "空頭（跌破 20/60/100 日均線）",
}


def _drawing_pad() -> np.ndarray | None:
    try:
        from streamlit_drawable_canvas import st_canvas
    except ImportError:
        st.warning("手繪需要安裝 streamlit-drawable-canvas，也可以改用預設圖形或上傳圖片。")
        return None
    try:
        # 深色畫布 + 白色筆跡：與 image_to_pattern 的二值化門檻搭配
        result = st_canvas(
            fill_color="white", stroke_width=4, stroke_color="white",
            background_color="#1a1a1a", height=260, width=460,
            key="pattern-canvas", return_image_data=True,
        )
    except Exception as exc:  # 第三方元件與新版 Streamlit 不相容時，不讓整頁壞掉
        st.warning(f"手繪元件無法載入（{type(exc).__name__}），請改用預設圖形或上傳圖片。")
        return None
    return None if result is None else result.image_data


def _preset_image() -> np.ndarray | None:
    names = sorted(p.stem for p in PRESET_DIR.glob("*.png")) if PRESET_DIR.is_dir() else []
    if not names:
        st.info(f"在 {PRESET_DIR} 放入 png 線圖，就會出現在這裡。")
        return None
    choice = st.selectbox("預設圖形", names, label_visibility="collapsed")
    image = Image.open(PRESET_DIR / f"{choice}.png").convert("RGB")
    st.image(image, width=300)
    return np.array(image)


def _uploaded_image() -> np.ndarray | None:
    file = st.file_uploader("上傳線圖", type=["png", "jpg", "jpeg"], label_visibility="collapsed")
    if file is None:
        return None
    image = Image.open(file).convert("RGB")
    st.image(image, width=300)
    return np.array(image)


def _run_search(db, industry, d1, d2, window, threshold, trend, pattern) -> None:
    cache = get_disk_cache()
    codes = get_universe().codes(db, industry)
    key = f"v2_window_{d1}_{d2}_{industry}_w{window}_s{WINDOW_STEP}"

    with st.spinner("建立比對索引（第一次較久，之後會讀快取）…"):
        index = cache.load(key)
        from_cache = index is not None
        if index is None:
            index = build_windows(db, codes, d1, d2, window)
            if index is not None:
                cache.save(key, index)

    if index is None:
        st.error("這個區間內沒有足夠的交易日。請拉長搜尋區間，或縮短比對天數。")
        return

    st.session_state[RESULT_KEY] = {
        "matches": search(index, pattern, threshold, trend),
        "best": best_score(index, pattern),
        "threshold": threshold,
        "pattern": pattern,
        "n_windows": index.n_windows,
        "n_stocks": index.n_stocks,
        "from_cache": from_cache,
    }
    st.session_state["page-pattern"] = 0


def _render_match(match: Match, pattern: np.ndarray) -> None:
    stock_card(
        scope="pattern",
        code=match.code,
        bars=match.bars,
        badges_html=pill(f"相似度 {match.score:.1%}") + change_pill(match.bars.change_pct),
        overlay=fit_overlay(pattern, match.bars.close),
    )


def render() -> None:
    db = require_db()
    uni = get_universe()
    today = date.today()

    page_header("圖形比對", "畫出你想找的走勢，或上傳一張線圖。系統會在市場上找出收盤價走勢最相似的股票。")

    with st.container(key="panel-filters"):
        c1, c2, c3, c4 = st.columns([1.1, 1.2, 1, 1.3])
        industry = industry_select(uni, c1)
        window = c2.slider("比對天數", 5, 120, 20)
        threshold = c3.slider("相似度門檻", 0.50, 0.99, 0.85, 0.01)
        trend = c4.selectbox("趨勢", list(TREND_LABELS), format_func=TREND_LABELS.get)
        span = st.date_input(
            "搜尋區間",
            value=(today - timedelta(days=30), today),
            max_value=today,
            help="只在這段期間內找符合圖形的視窗。區間至少要涵蓋「比對天數」個交易日。",
        )

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        source = st.radio("圖形來源", SOURCES, horizontal=True)
        image = {"手繪": _drawing_pad, "預設圖形": _preset_image, "上傳圖片": _uploaded_image}[source]()
    pattern = image_to_pattern(image, window)
    with right:
        st.markdown("**系統看到的走勢**")
        if pattern is None:
            empty_state("還沒有偵測到筆跡", "在左邊畫一條走勢線，或選擇圖形，這裡會顯示將用來比對的曲線。")
        else:
            st.plotly_chart(pattern_preview(pattern), width="stretch", key="pattern-preview")

    range_ok = isinstance(span, (tuple, list)) and len(span) == 2
    if not range_ok:
        st.info("請在搜尋區間選好起訖兩個日期。")
    if st.button("開始比對", type="primary", disabled=pattern is None or not range_ok):
        _run_search(db, industry, span[0], span[1], window, threshold, trend, pattern)

    result = st.session_state.get(RESULT_KEY)
    if result is None:
        return

    st.divider()
    matches = result["matches"]
    stat_row(
        [
            ("符合的股票", f"{len(matches)} 檔"),
            ("掃描股票", f"{result['n_stocks']:,} 檔"),
            ("比對視窗", f"{result['n_windows']:,} 個"),
        ]
    )
    if not matches:
        best = result["best"]
        gap = (
            f"這個區間裡最接近的視窗相似度是 {best:.1%}，門檻設在 {result['threshold']:.0%}。"
            if best is not None
            else "這個圖形太平，沒有可以比對的形狀。"
        )
        empty_state("沒有符合的股票", f"{gap}試著調低門檻、放寬趨勢條件，或拉長搜尋區間。")
        return
    paged_grid(
        matches,
        lambda m: _render_match(m, result["pattern"]),
        scope="pattern",
    )
