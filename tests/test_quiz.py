import random

import numpy as np
import pandas as pd

from conftest import make_frame
from twstock.analysis.quiz import (
    FUTURE_DAYS, QUIZ_DAYS, Leaderboard, Scoreboard, draw_question,
)
from twstock.data.store import Database

LONG_AGO = pd.Timestamp("2027-01-01")  # 讓 6 個月門檻不擋住測試資料


def test_question_shape_and_answer_match_the_data(market):
    q = draw_question(market, random.Random(0), now=LONG_AGO)
    assert len(q.shown) == QUIZ_DAYS and len(q.future) == FUTURE_DAYS
    assert q.shown.dates[-1] < q.future.dates[0]                  # 題目與揭曉不重疊，沒有偷看未來
    assert q.answer == ("漲" if q.future_close > q.last_close else "跌")
    assert q.change_pct == q.future_close / q.last_close - 1
    assert len(q.revealed) == QUIZ_DAYS + FUTURE_DAYS
    assert q.revealed.dates.is_monotonic_increasing


def test_draw_question_with_real_clock_and_second_resolution_index():
    """預設用 Timestamp.now()，且日期索引為 datetime64[s]（pandas 3 讀入真實資料庫的樣子）。"""
    frame = make_frame({"1101": 50 + np.sin(np.arange(900) / 9)}, start="2021-01-01")
    frame.index = frame.index.as_unit("s")
    q = draw_question(Database(frame), random.Random(0))
    assert q is not None and len(q.shown) == QUIZ_DAYS


def test_question_respects_age_cutoff(market):
    """資料最後一天離 now 不到 6 個月時，出題日必須提早，讓答案有 3 個月後的資料可查。"""
    now = market.latest_date + pd.Timedelta(days=30)
    cutoff = now - pd.DateOffset(months=6)
    for seed in range(20):
        q = draw_question(market, random.Random(seed), now=now)
        assert q.shown.dates[-1] <= cutoff


def test_returns_none_when_no_stock_is_old_enough(market):
    assert draw_question(market, random.Random(0), now=pd.Timestamp("2024-02-01")) is None


def test_halted_stocks_never_become_questions():
    flat = Database(make_frame({"9999": np.full(300, 12.0)}))
    assert draw_question(flat, random.Random(0), now=LONG_AGO) is None


def test_scoring_with_streak_bonus():
    board = Scoreboard()
    assert [board.record(True, 2) for _ in range(3)] == [2, 2, 3]   # 第 3 連勝起加 1 分
    assert board.record(False, 2) == 0 and board.streak == 0
    assert board.record(True, 2) == 2                                # 連勝歸零後重新計算
    assert (board.score, board.total, board.correct) == (9, 5, 4)
    assert board.accuracy == 4 / 5


def test_leaderboard_keeps_top_entries_only():
    lb = Leaderboard(limit=3)
    lb.submit("   ", Scoreboard(score=99, total=1))                  # 沒名字：不登記
    lb.submit("A", Scoreboard(score=0, total=0))                     # 沒玩過：不登記
    for name, score in [("A", 5), ("B", 9), ("C", 1), ("D", 7)]:
        lb.submit(name, Scoreboard(score=score, correct=1, total=2))
    assert [e["name"] for e in lb.entries] == ["B", "D", "A"]
