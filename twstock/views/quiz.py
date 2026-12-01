"""猜漲跌挑戰頁。出題與計分邏輯在 twstock/analysis/quiz.py。"""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from twstock.analysis.quiz import DIFFICULTY, FUTURE_DAYS, QUIZ_DAYS, Leaderboard, Question, Scoreboard, draw_question
from twstock.ui.charts import candle_figure
from twstock.ui.components import change_pill, empty_state, page_header, pill, stat_row
from twstock.ui.state import get_universe, require_db

BOARD, QUESTION, LAST, LEADERS, NO_QUESTION = (
    "quiz-board", "quiz-question", "quiz-last", "quiz-leaders", "quiz-no-question",
)


def _init_state() -> None:
    st.session_state.setdefault(BOARD, Scoreboard())
    st.session_state.setdefault(LEADERS, Leaderboard())
    st.session_state.setdefault(QUESTION, None)
    st.session_state.setdefault(LAST, None)         # 本題作答結果：(猜的, 是否答對, 得分)
    st.session_state.setdefault(NO_QUESTION, False)


# ── callbacks：按鈕按下後、頁面重新執行之前先跑，所以不需要 st.rerun() ─────────
def _next_question(db) -> None:
    question = draw_question(db)
    st.session_state[QUESTION] = question
    st.session_state[LAST] = None
    st.session_state[NO_QUESTION] = question is None


def _answer(guess: str, base_points: int) -> None:
    question: Question = st.session_state[QUESTION]
    correct = guess == question.answer
    points = st.session_state[BOARD].record(correct, base_points)
    st.session_state[LAST] = (guess, correct, points)


def _reset(player: str) -> None:
    st.session_state[LEADERS].submit(player, st.session_state[BOARD])
    st.session_state[BOARD] = Scoreboard()
    st.session_state[QUESTION] = None
    st.session_state[LAST] = None


def _result_card(question: Question, last: tuple[str, bool, int], streak: int) -> None:
    guess, correct, points = last
    name = get_universe().name(question.code)
    title = "答對了" if correct else "答錯了"
    detail = f"你猜{guess}，實際{question.answer}。" + (f"得 {points} 分。" if correct else "")
    if correct and streak >= 3:
        detail += f"連勝 {streak} 題。"
    with st.container(key="card-quiz-result"):
        st.markdown(
            f'<div class="tw-head"><span class="tw-code">{html.escape(title)}</span>'
            f'<span class="tw-name">{html.escape(detail)}</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="tw-head" style="margin-top:.6rem"><span class="tw-code">{html.escape(question.code)}</span>'
            f'<span class="tw-name">{html.escape(name)}</span><span class="tw-spacer"></span>'
            f'{pill(f"出題日收盤 {question.last_close:,.2f}")}'
            f'{pill(f"{FUTURE_DAYS} 個交易日後 {question.future_close:,.2f}")}'
            f'{change_pill(question.change_pct, prefix="漲跌")}</div>',
            unsafe_allow_html=True,
        )


def _leaderboard_table(leaders: Leaderboard) -> None:
    if not leaders.entries:
        return
    st.markdown("**排行榜**（只記錄在這次開啟的頁面內）")
    table = pd.DataFrame(
        [
            {"玩家": e["name"], "積分": e["score"], "答對": f"{e['correct']}/{e['total']}",
             "正確率": f"{e['correct'] / e['total']:.0%}"}
            for e in leaders.entries
        ]
    )
    table.index = table.index + 1
    table.index.name = "名次"
    st.dataframe(table, width="stretch")


def render() -> None:
    db = require_db()
    _init_state()
    board: Scoreboard = st.session_state[BOARD]

    page_header(
        "猜漲跌挑戰",
        f"隨機抽一檔股票，看它過去 {QUIZ_DAYS} 個交易日的 K 線，猜 {FUTURE_DAYS} 個交易日（約 3 個月）後收盤是漲還是跌。"
        "答對有分數，連勝 3 題之後每題加 1 分。",
    )

    with st.container(key="panel-quiz-setup"):
        c1, c2 = st.columns(2)
        player = c1.text_input("名字（上排行榜用）", key="quiz-player", placeholder="輸入名字")
        level = c2.selectbox("難度（只影響每題基本分數）", list(DIFFICULTY), index=1, key="quiz-level")
        base_points = DIFFICULTY[level]
        stat_row(
            [
                ("積分", str(board.score)),
                ("答對題數", f"{board.correct} / {board.total}"),
                ("目前連勝", str(board.streak)),
            ]
        )

    question: Question | None = st.session_state[QUESTION]
    last = st.session_state[LAST]
    answered = last is not None

    left, right = st.columns(2)
    left.button(
        "下一題" if answered else ("換一題" if question else "出題"),
        type="primary" if question is None or answered else "secondary",
        on_click=_next_question, args=(db,), width="stretch",
    )
    right.button("結算並重設積分", on_click=_reset, args=(player,), width="stretch")

    if st.session_state[NO_QUESTION]:
        empty_state("找不到可以出題的股票", "資料庫裡需要有上市超過 9 個月、且最近有交易的股票。請先更新資料庫。")
    elif question is None:
        empty_state("準備好了就按「出題」", "股票名稱會在你作答之後才揭曉。")
    else:
        shown = question.revealed if answered else question.shown
        st.plotly_chart(
            candle_figure(
                shown, height=420,
                highlight_from=QUIZ_DAYS if answered else None,
                highlight_label=f"{FUTURE_DAYS} 個交易日後",
            ),
            width="stretch",
            key=f"quiz-chart-{id(question)}-{answered}",
        )
        if answered:
            _result_card(question, last, board.streak)
        else:
            up, down = st.columns(2)
            up.button("漲", key="quiz-up", on_click=_answer, args=("漲", base_points), type="primary", width="stretch")
            down.button("跌", key="quiz-down", on_click=_answer, args=("跌", base_points), width="stretch")

    _leaderboard_table(st.session_state[LEADERS])
