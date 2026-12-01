"""台股量價篩選器 ── 入口。啟動：streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="台股量價篩選器", page_icon=":material/candlestick_chart:", layout="wide")

from twstock.ui import sidebar  # noqa: E402  (set_page_config 必須是第一個 Streamlit 指令)
from twstock.ui.theme import inject_css  # noqa: E402
from twstock.views import heatmap, kd, pattern, quiz, sharpe  # noqa: E402

pages = [
    st.Page(heatmap.render, title="產業熱力圖", icon=":material/grid_view:", url_path="heatmap", default=True),
    st.Page(pattern.render, title="圖形比對", icon=":material/draw:", url_path="pattern"),
    st.Page(kd.render, title="KD 掃描", icon=":material/show_chart:", url_path="kd"),
    st.Page(sharpe.render, title="夏普值排行", icon=":material/leaderboard:", url_path="sharpe"),
    st.Page(quiz.render, title="猜漲跌挑戰", icon=":material/quiz:", url_path="quiz"),
]

current = st.navigation(pages, position="top")
inject_css()
sidebar.render()
current.run()
