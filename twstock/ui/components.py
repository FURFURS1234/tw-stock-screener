"""可重複使用的介面元件：標題、統計列、結果卡片、分頁。"""
from __future__ import annotations

import html
from collections.abc import Callable, Sequence
from typing import TypeVar

import numpy as np
import streamlit as st

from twstock.config import earning_call_url, goodinfo_url
from twstock.models import Bars
from twstock.ui.charts import candle_figure
from twstock.ui.detail import open_detail
from twstock.ui.state import get_universe

T = TypeVar("T")


def page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="tw-header"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def industry_select(uni, container=st) -> str:
    """產業下拉選單；產業對照表讀取失敗時，在下方顯示原因。"""
    choice = container.selectbox("產業", uni.industry_options())
    if uni.problem:
        container.caption(uni.problem)
    return choice


def stat_row(items: Sequence[tuple[str, str]]) -> None:
    cells = "".join(
        f'<div class="tw-stat"><b>{html.escape(value)}</b><span>{html.escape(label)}</span></div>'
        for label, value in items
    )
    st.markdown(f'<div class="tw-stats">{cells}</div>', unsafe_allow_html=True)


def empty_state(title: str, body_html: str) -> None:
    """body_html 會原樣輸出，只放程式內部寫死的文字。"""
    st.markdown(
        f'<div class="tw-empty"><strong>{html.escape(title)}</strong><p>{body_html}</p></div>',
        unsafe_allow_html=True,
    )


def change_pill(pct: float, prefix: str = "區間") -> str:
    tone = "tw-up" if pct >= 0 else "tw-down"
    return f'<span class="tw-pill {tone}">{prefix} {pct:+.1%}</span>'


def pill(text: str, tone: str = "") -> str:
    return f'<span class="tw-pill {tone}">{html.escape(text)}</span>'


def stock_card(
    *,
    scope: str,
    code: str,
    bars: Bars,
    badges_html: str,
    height: int = 300,
    kd: tuple[np.ndarray, np.ndarray] | None = None,
    overlay: np.ndarray | None = None,
) -> None:
    name = get_universe().name(code)
    with st.container(key=f"card-{scope}-{code}"):
        st.markdown(
            f'<div class="tw-head"><span class="tw-code">{html.escape(code)}</span>'
            f'<span class="tw-name">{html.escape(name)}</span>'
            f'<span class="tw-spacer"></span>{badges_html}</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            candle_figure(bars, height=height, kd=kd, overlay=overlay),
            width="stretch",
            key=f"chart-{scope}-{code}",
        )
        c1, c2, c3 = st.columns([1.3, 1, 1])
        if c1.button("看一年走勢", key=f"open-{scope}-{code}", width="stretch"):
            open_detail(code)
        c2.link_button("基本面", goodinfo_url(code), width="stretch")
        c3.link_button("法說會", earning_call_url(code), width="stretch")


def paged_grid(
    items: Sequence[T],
    render: Callable[[T], None],
    *,
    scope: str,
    per_page: int = 6,
    columns: int = 2,
) -> None:
    """分頁 + 多欄網格。頁碼存在 session_state，切換頁面後回來仍會保留。"""
    page_key = f"page-{scope}"
    pages = max(1, -(-len(items) // per_page))
    page = min(st.session_state.get(page_key, 0), pages - 1)

    def go(delta: int) -> None:
        st.session_state[page_key] = max(0, min(pages - 1, st.session_state.get(page_key, 0) + delta))

    def pager(position: str) -> None:
        if pages == 1:
            return
        left, mid, right = st.columns([1, 2, 1])
        left.button("上一頁", key=f"{page_key}-prev-{position}", disabled=page == 0,
                    on_click=go, args=(-1,), width="stretch")
        mid.markdown(
            f'<div style="text-align:center;padding-top:.45rem">第 {page + 1} / {pages} 頁</div>',
            unsafe_allow_html=True,
        )
        right.button("下一頁", key=f"{page_key}-next-{position}", disabled=page >= pages - 1,
                     on_click=go, args=(1,), width="stretch")

    pager("top")
    visible = items[page * per_page : (page + 1) * per_page]
    for row_start in range(0, len(visible), columns):
        cols = st.columns(columns)
        for col, item in zip(cols, visible[row_start : row_start + columns]):
            with col:
                render(item)
    pager("bottom")
