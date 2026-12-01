"""側邊欄（導覽下方）：資料狀態與快取管理。"""
from __future__ import annotations

import streamlit as st

from twstock.config import DATA_DIR
from twstock.data.demo import DEMO_FLAG_NAME
from twstock.ui.state import get_db, get_disk_cache


def render() -> None:
    cache = get_disk_cache()
    with st.sidebar:
        st.divider()
        db = get_db()
        if db is None:
            st.markdown('<div class="tw-status">尚未建立資料庫</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                f'<div class="tw-status">資料更新至 <b>{db.latest_date:%Y-%m-%d}</b><br>'
                f"收錄 <b>{len(db.codes):,}</b> 檔股票</div>",
                unsafe_allow_html=True,
            )

        if db is not None and (DATA_DIR / DEMO_FLAG_NAME).exists():
            st.markdown(
                '<div class="tw-status"><span class="tw-pill">模擬資料</span> 這不是真實股價</div>',
                unsafe_allow_html=True,
            )

        with st.expander("快取管理"):
            entries = cache.entries()
            if not entries:
                st.caption("目前沒有快取檔案")
            for entry in entries:
                left, right = st.columns([4, 1])
                note = "（已過期）" if entry.stale else ""
                left.caption(f"{entry.name}{note}\n\n{entry.saved_at[:16]}　{entry.size_mb} MB")
                right.button("刪除", key=f"del-{entry.name}", on_click=cache.delete, args=(entry.name,))
            if entries:
                st.button("清除全部快取", key="clear-cache", on_click=cache.clear, width="stretch")

        st.caption("僅供研究與學習，不構成投資建議。")
