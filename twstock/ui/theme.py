"""色彩 token 與全站 CSS。

風格參考 finviz 這類看盤網站：白底、深色頂欄、小字密排、直角細框線、藍色連結、
漲跌用整格底色標示。紅與綠只表示「漲跌」（台灣習慣：紅漲、綠跌），介面其餘部分不使用紅綠。
"""
from __future__ import annotations

import streamlit as st

INK = "#1f2933"
MUTED = "#6b7683"
LINE = "#d5dae0"
GRID = "#eceff3"
PAPER = "#ffffff"
SURFACE = "#ffffff"
STRIP = "#f1f3f6"       # 表頭 / 卡片標頭底色
NAVY = "#141a26"        # 頂欄
BRAND = "#2563c9"       # 連結與強調（藍）
BRAND_SOFT = "#e2ebfa"
AMBER = "#e08a00"       # KD 的 D 線
UP = "#d93a35"          # 上漲（圖表用）
DOWN = "#17894f"        # 下跌（圖表用）
UP_TEXT = "#b3261e"     # 上漲（文字用，對比度較高）
UP_SOFT = "#fbe3e1"
DOWN_TEXT = "#0b6b3a"
DOWN_SOFT = "#dff1e6"

FONT_STACK = '"Segoe UI", Arial, "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif'

_CSS = f"""
<style>
:root {{
  --ink: {INK}; --muted: {MUTED}; --line: {LINE}; --strip: {STRIP};
  --brand: {BRAND}; --brand-soft: {BRAND_SOFT}; --navy: {NAVY};
}}

html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp button,
.stApp input, .stApp textarea, .stApp div[data-baseweb] {{
  font-family: {FONT_STACK};
}}
.stApp {{ background: {PAPER}; color: var(--ink); font-size: 13px; }}
.stApp p, .stApp li, .stApp label {{ font-size: 13px; }}
[data-testid="stMainBlockContainer"], .block-container {{ padding-top: 4.5rem; max-width: 1280px; }}

/* 頂欄（含頁面導覽） */
[data-testid="stHeader"] {{ background: var(--navy); border-bottom: 2px solid var(--brand); }}
[data-testid="stHeader"] a, [data-testid="stHeader"] span, [data-testid="stHeader"] button {{ color: #e6eaf0; }}
[data-testid="stHeader"] a[aria-current="page"], [data-testid="stHeader"] a:hover {{ color: #fff; background: rgba(255,255,255,.12); }}

/* 標題：一行小標題 + 說明，不佔空間 */
.tw-header {{ border-bottom: 1px solid var(--line); margin: 0 0 .8rem; padding-bottom: .5rem; }}
.tw-header h1 {{ font-size: 1.15rem; font-weight: 700; line-height: 1.3; color: var(--ink);
  margin: 0; padding: 0; letter-spacing: 0; }}
.tw-header p {{ color: var(--muted); margin: .15rem 0 0; font-size: 12px; line-height: 1.5; }}

/* 面板與結果卡片：直角、細框線 */
[class*="st-key-panel-"], [class*="st-key-card-"] {{
  background: {SURFACE}; border: 1px solid var(--line); border-radius: 0; padding: .7rem .8rem;
}}
[class*="st-key-panel-"] {{ background: var(--strip); }}
[class*="st-key-card-"] {{ padding: 0 0 .5rem; gap: .3rem; }}
[class*="st-key-card-"] > div:not(:first-child) {{ padding: 0 .5rem; }}

/* 卡片標頭：像 finviz 圖表上方的代號列 */
.tw-head {{ display: flex; align-items: center; gap: .4rem; flex-wrap: wrap;
  background: var(--strip); border-bottom: 1px solid var(--line); padding: .3rem .6rem; }}
.tw-code {{ font-weight: 700; font-size: 14px; color: var(--brand); font-variant-numeric: tabular-nums; }}
.tw-name {{ color: var(--ink); font-size: 12px; }}
.tw-spacer {{ flex: 1; }}
.tw-pill {{
  display: inline-block; padding: 0 6px; border-radius: 0; font-size: 12px; line-height: 20px;
  font-weight: 600; font-variant-numeric: tabular-nums; background: var(--brand-soft); color: var(--brand);
}}
.tw-up   {{ background: {UP_SOFT};   color: {UP_TEXT}; }}
.tw-down {{ background: {DOWN_SOFT}; color: {DOWN_TEXT}; }}

/* 統計列：一條橫向資訊帶 */
.tw-stats {{ display: flex; flex-wrap: wrap; background: var(--strip); border: 1px solid var(--line);
  margin: .6rem 0 .8rem; }}
.tw-stat {{ padding: .35rem 1rem; border-right: 1px solid var(--line); display: flex; gap: .5rem; align-items: baseline; }}
.tw-stat b {{ font-size: 15px; font-weight: 700; font-variant-numeric: tabular-nums; order: 2; }}
.tw-stat span {{ color: var(--muted); font-size: 12px; order: 1; }}

/* 空狀態 */
.tw-empty {{ border: 1px solid var(--line); border-left: 3px solid var(--brand); padding: .9rem 1rem; background: {STRIP}; }}
.tw-empty strong {{ display: block; font-size: 13px; margin-bottom: .2rem; }}
.tw-empty p {{ margin: 0; color: var(--muted); line-height: 1.6; }}

/* 側邊欄資料狀態 */
.tw-status {{ font-size: 12px; line-height: 1.7; color: var(--muted); }}
.tw-status b {{ color: var(--ink); font-variant-numeric: tabular-nums; }}

/* 表單元件與按鈕：緊湊、直角 */
.stButton > button, .stDownloadButton > button, .stLinkButton > a {{
  border-radius: 2px; min-height: 2rem; padding: .1rem .7rem; font-size: 12px; }}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"] {{ border-radius: 2px; }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--line); }}
hr {{ margin: .8rem 0; }}
a {{ color: var(--brand); }}

@media (max-width: 640px) {{ .tw-stat {{ padding: .3rem .6rem; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
