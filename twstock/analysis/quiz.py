"""猜漲跌小遊戲的出題與計分（純邏輯，不依賴 Streamlit）。

出題：隨機抽一檔股票、隨機抽一個時間點，顯示該時間點之前 90 個交易日的 K 線；
答案是「63 個交易日（約 3 個月）後的收盤價」比出題當天高還是低。
為了確保一定有「3 個月後」的資料，出題時間點至少要在 6 個月前。
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from twstock.data.store import Database
from twstock.models import Bars, as_second

QUIZ_DAYS = 90       # 題目顯示的交易日數
FUTURE_DAYS = 63     # 答案距離出題日的交易日數（約 3 個月）
MIN_AGE_MONTHS = 6   # 出題時間點距今至少幾個月
STREAK_BONUS_FROM = 3

# 難度只影響每題基本分數
DIFFICULTY: dict[str, int] = {"簡單": 1, "普通": 2, "困難": 3}


@dataclass(eq=False)
class Question:
    shown: Bars      # 題目：出題日之前 QUIZ_DAYS 根 K 棒
    future: Bars     # 揭曉：出題日之後 FUTURE_DAYS 根 K 棒
    answer: str      # "漲" 或 "跌"（持平視為「跌」）

    @property
    def code(self) -> str:
        return self.shown.code

    @property
    def last_close(self) -> float:
        return float(self.shown.close[-1])

    @property
    def future_close(self) -> float:
        return float(self.future.close[-1])

    @property
    def change_pct(self) -> float:
        return self.future_close / self.last_close - 1

    @property
    def revealed(self) -> Bars:
        """題目 + 揭曉段接成一張圖。"""
        return self.shown.concat(self.future)


def draw_question(
    db: Database,
    rng: random.Random | None = None,
    now: pd.Timestamp | None = None,
) -> Question | None:
    """找不到符合條件的題目時回傳 None。"""
    rng = rng or random.Random()
    cutoff = as_second((now or pd.Timestamp.now()) - pd.DateOffset(months=MIN_AGE_MONTHS))

    codes = db.codes
    rng.shuffle(codes)
    for code in codes:
        bars = db.bars(code)
        if bars is None or len(bars) < QUIZ_DAYS + FUTURE_DAYS + 10:
            continue

        last_allowed = int(bars.dates.searchsorted(cutoff, side="right")) - 1
        upper = min(last_allowed, len(bars) - FUTURE_DAYS)
        if upper < QUIZ_DAYS:
            continue

        end = rng.randint(QUIZ_DAYS, upper)
        shown = bars.slice(end - QUIZ_DAYS, end)
        future = bars.slice(end, end + FUTURE_DAYS)
        if shown.volume.sum() == 0 or np.ptp(shown.close) == 0 or shown.close[-1] <= 0:
            continue  # 停止交易的股票出不了有意義的題目

        answer = "漲" if future.close[-1] > shown.close[-1] else "跌"
        return Question(shown=shown, future=future, answer=answer)
    return None


@dataclass
class Scoreboard:
    score: int = 0
    streak: int = 0
    total: int = 0
    correct: int = 0

    @property
    def accuracy(self) -> float:
        return self.correct / self.total if self.total else 0.0

    def record(self, is_correct: bool, base_points: int) -> int:
        """登記一題的結果，回傳這題得到的分數。連勝達 3 題以後，每題多 1 分。"""
        self.total += 1
        if not is_correct:
            self.streak = 0
            return 0
        self.correct += 1
        self.streak += 1
        points = base_points + (1 if self.streak >= STREAK_BONUS_FROM else 0)
        self.score += points
        return points


@dataclass
class Leaderboard:
    """本次 session 的排行榜（只保留前 limit 名，分數相同時先達成者在前）。"""

    limit: int = 10
    entries: list[dict] = field(default_factory=list)

    def submit(self, name: str, board: Scoreboard) -> None:
        if not name.strip() or board.total == 0:
            return
        self.entries.append(
            {"name": name.strip(), "score": board.score, "correct": board.correct, "total": board.total}
        )
        self.entries.sort(key=lambda e: e["score"], reverse=True)  # sort 為穩定排序
        del self.entries[self.limit :]
