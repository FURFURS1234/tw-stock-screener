"""Plotly 圖表：K 線 + 成交量 + KD，可疊上使用者畫的走勢。"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from twstock.models import Bars
from twstock.ui import theme


def candle_figure(
    bars: Bars,
    *,
    height: int = 320,
    kd: tuple[np.ndarray, np.ndarray] | None = None,
    overlay: np.ndarray | None = None,
    overlay_name: str = "你畫的走勢",
    label_fmt: str = "%m/%d",
    highlight_from: int | None = None,
    highlight_label: str = "",
) -> go.Figure:
    """kd=(K, D) 時在下方加 KD 子圖；overlay 為已對齊價格的虛線（見 pattern.fit_overlay）。
    highlight_from 為第幾根 K 棒起（從 0 算）以底色標示，例如小遊戲的「揭曉段」。"""
    x = bars.labels(label_fmt)
    has_kd = kd is not None

    fig = make_subplots(
        rows=2 if has_kd else 1,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.68, 0.32] if has_kd else [1.0],
        vertical_spacing=0.05,
        specs=[[{"secondary_y": True}]] + ([[{"secondary_y": False}]] if has_kd else []),
    )

    fig.add_trace(
        go.Candlestick(
            x=x,
            open=bars.open,
            high=bars.high,
            low=bars.low,
            close=bars.close,
            name="K 棒",
            showlegend=False,
            increasing=dict(line=dict(color=theme.UP), fillcolor=theme.UP),
            decreasing=dict(line=dict(color=theme.DOWN), fillcolor=theme.DOWN),
            hovertext=[
                f"開 {o:.2f}　高 {h:.2f}　低 {l:.2f}　收 {c:.2f}"
                for o, h, l, c in zip(bars.open, bars.high, bars.low, bars.close)
            ],
            hoverinfo="x+text",
        ),
        row=1,
        col=1,
        secondary_y=False,
    )

    volume = bars.volume / 1000  # 股 → 張
    fig.add_trace(
        go.Bar(
            x=x,
            y=volume,
            name="成交量",
            showlegend=False,
            marker_color=[
                "rgba(217,58,53,0.35)" if c >= o else "rgba(23,137,79,0.35)"
                for o, c in zip(bars.open, bars.close)
            ],
            hovertemplate="量 %{y:,.0f} 張<extra></extra>",
        ),
        row=1,
        col=1,
        secondary_y=True,
    )

    if overlay is not None:
        fig.add_trace(
            go.Scatter(
                x=x,
                y=overlay,
                mode="lines",
                name=overlay_name,
                line=dict(color=theme.INK, width=2, dash="dash"),
                hoverinfo="skip",
            ),
            row=1,
            col=1,
            secondary_y=False,
        )

    if highlight_from is not None:
        # category 軸以 0 起算的位置當座標；-0.5 讓底色從該根 K 棒的左緣開始
        fig.add_vrect(
            x0=highlight_from - 0.5, x1=len(x) - 0.5,
            fillcolor=theme.BRAND_SOFT, opacity=0.7, line_width=0, layer="below",
            annotation_text=highlight_label, annotation_position="top left",
            annotation_font=dict(color=theme.BRAND, size=12),
            row=1, col=1,
        )

    if has_kd:
        k_line, d_line = kd
        fig.add_trace(
            go.Scatter(x=x, y=k_line, name="K", line=dict(color=theme.BRAND, width=1.6),
                       hovertemplate="K %{y:.1f}<extra></extra>"),
            row=2, col=1,
        )
        fig.add_trace(
            go.Scatter(x=x, y=d_line, name="D", line=dict(color=theme.AMBER, width=1.6),
                       hovertemplate="D %{y:.1f}<extra></extra>"),
            row=2, col=1,
        )
        for level in (20, 80):
            fig.add_hline(y=level, line_dash="dot", line_color=theme.LINE, row=2, col=1)

    fig.update_layout(
        height=height,
        margin=dict(l=4, r=4, t=6, b=4),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme.SURFACE,
        font=dict(family=theme.FONT_STACK, color=theme.INK, size=11),
        hovermode="x unified",
        showlegend=has_kd or overlay is not None,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0),
    )
    fig.update_xaxes(type="category", nticks=8, showgrid=True, gridcolor=theme.GRID, linecolor=theme.LINE,
                     rangeslider_visible=False)
    fig.update_yaxes(gridcolor=theme.GRID, zeroline=False, side="right")
    fig.update_yaxes(
        showgrid=False,
        showticklabels=False,
        range=[0, float(volume.max()) * 4 if volume.max() > 0 else 1],
        row=1, col=1, secondary_y=True,
    )
    if has_kd:
        fig.update_yaxes(range=[0, 100], dtick=20, row=2, col=1)
    return fig


def pattern_preview(pattern: np.ndarray, height: int = 150) -> go.Figure:
    """把轉換後的走勢向量畫成一條線，讓使用者確認系統「看到」的形狀。"""
    fig = go.Figure(
        go.Scatter(y=pattern, mode="lines", line=dict(color=theme.BRAND, width=3), hoverinfo="skip")
    )
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme.SURFACE,
        xaxis=dict(visible=False),
        yaxis=dict(visible=False, range=[-0.08, 1.08]),
        showlegend=False,
    )
    return fig


def _heat_color(pct: float, scale: float) -> str:
    """漲跌幅 → 色塊顏色（紅漲綠跌）；|pct| 達 scale 時最深，接近 0 時偏灰。"""
    t = min(abs(pct) / scale, 1.0)
    if t < 0.02:
        return "#8a929c"
    lo, hi = ((124, 66, 66), (214, 48, 49)) if pct > 0 else ((60, 100, 78), (32, 160, 90))
    return "rgb({},{},{})".format(*(round(a + (b - a) * t) for a, b in zip(lo, hi)))


def heat_treemap(table, summary, scale: float, height: int = 640) -> go.Figure:
    """產業 → 個股的方塊圖：大小是成交金額，顏色是漲跌幅。"""
    ids, labels, parents, values, colors, text, hover = [], [], [], [], [], [], []
    for r in summary.itertuples():
        ids.append(f"i:{r.industry}"); labels.append(r.industry); parents.append("")
        values.append(float(r.turnover)); colors.append(theme.STRIP)
        text.append(f"{r.change_pct:+.2%}")
        hover.append(f"{r.industry}<br>加權漲跌 {r.change_pct:+.2%}<br>{r.count} 檔")
    for r in table.itertuples():
        ids.append(f"s:{r.code}"); labels.append(f"{r.code} {r.name}"); parents.append(f"i:{r.industry}")
        values.append(float(r.turnover)); colors.append(_heat_color(r.change_pct, scale))
        text.append(f"{r.change_pct:+.2%}")
        hover.append(f"{r.code} {r.name}<br>收盤 {r.close:,.2f}<br>漲跌 {r.change_pct:+.2%}<br>成交金額 {r.turnover / 1e8:,.2f} 億")
    fig = go.Figure(
        go.Treemap(
            ids=ids, labels=labels, parents=parents, values=values, text=text,
            branchvalues="total", marker=dict(colors=colors, line=dict(width=1, color="#ffffff")),
            textinfo="label+text", hovertext=hover, hoverinfo="text",
            textfont=dict(family=theme.FONT_STACK, color="#ffffff", size=12),
            pathbar=dict(visible=False), tiling=dict(pad=2),
        )
    )
    fig.update_traces(marker_pad=dict(t=18, l=2, r=2, b=2), selector=dict(type="treemap"))
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig
