import numpy as np
import pandas as pd
import pytest

from twstock.analysis.sharpe import compute_sharpe, rank


def test_daily_sharpe_matches_manual_calculation():
    prices = np.array([100.0, 101.0, 100.0, 102.0, 103.0])
    dates = pd.bdate_range("2024-01-01", periods=5)
    returns = pd.Series(prices).pct_change().dropna()
    expected = (returns.mean() * 252 - 0.02) / (returns.std() * np.sqrt(252))

    stats = compute_sharpe(dates, prices, "日", 0.02)
    assert stats.sharpe == pytest.approx(expected)
    assert stats.n_obs == 4
    assert stats.last_price == 103.0


def test_zero_volatility_gives_zero_sharpe():
    dates = pd.bdate_range("2024-01-01", periods=10)
    stats = compute_sharpe(dates, np.full(10, 50.0), "日")
    assert stats.sharpe == 0.0


def test_too_few_observations_returns_none():
    dates = pd.bdate_range("2024-01-01", periods=3)
    assert compute_sharpe(dates, [1.0, 2.0, 3.0], "日") is None


@pytest.mark.parametrize("freq", ["日", "周", "月"])
def test_all_frequencies_run(freq):
    dates = pd.bdate_range("2023-01-02", periods=300)
    prices = 100 * np.exp(np.cumsum(np.random.default_rng(2).normal(0.0005, 0.01, 300)))
    stats = compute_sharpe(dates, prices, freq)
    assert stats is not None and np.isfinite(stats.sharpe)


def test_rank_orders_by_sharpe(market):
    table = rank(market, market.codes, {"1101": "上升股"}, "2024-01-01", "2025-12-31")
    assert table.index[0] == 1
    assert list(table["夏普值"]) == sorted(table["夏普值"], reverse=True)
    assert table.loc[table["代號"] == "1101", "名稱"].iloc[0] == "上升股"
