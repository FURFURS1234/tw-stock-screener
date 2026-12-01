import pandas as pd
import pytest

from twstock.analysis.heatmap import industry_summary, period_changes

NAMES = {"1101": "甲", "2002": "乙", "3003": "丙", "4004": "丁"}
IND = {"1101": "水泥", "2002": "鋼鐵", "3003": "鋼鐵", "4004": "水泥"}


def test_changes_match_manual_calculation(market):
    codes = ["1101", "2002", "3003", "4004"]
    for period, n in (("日", 1), ("周", 5), ("月", 21)):
        table = period_changes(market, codes, NAMES, IND, period).set_index("code")
        close = market.bars("1101").close
        assert table.loc["1101", "change_pct"] == pytest.approx(close[-1] / close[-n - 1] - 1)
        assert table.loc["2002", "change_pct"] < 0 < table.loc["1101", "change_pct"]
        assert table.loc["4004", "change_pct"] == pytest.approx(0)
        assert table.loc["1101", "industry"] == "水泥"


def test_skips_stocks_without_enough_history_or_volume(market):
    assert period_changes(market, ["9999"], NAMES, IND, "日").empty


def test_industry_summary_is_turnover_weighted():
    table = pd.DataFrame({
        "industry": ["A", "A", "B"], "change_pct": [0.10, 0.0, -0.02], "turnover": [3.0, 1.0, 5.0],
    })
    out = industry_summary(table).set_index("industry")
    assert out.loc["A", "change_pct"] == pytest.approx(0.075)
    assert out.loc["A", "count"] == 2
    assert list(out.index) == ["B", "A"]  # 成交金額大的在前
