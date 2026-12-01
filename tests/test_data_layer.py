import os
import time

import numpy as np
import pandas as pd
import pytest

from conftest import make_frame
from twstock.data.cache import DiskCache
from twstock.data.store import Database, Universe, load_universe
from twstock.data.updater import parse_codes


def test_database_bars_and_lookup(market):
    assert set(market.codes) == {"1101", "2002", "3003", "4004"}
    bars = market.bars("1101", "2025-01-01", "2025-01-31")
    assert bars.dates.min() >= pd.Timestamp("2025-01-01")
    assert len(bars) == len(bars.open) == len(bars.volume)
    assert market.bars("9999") is None
    assert "1101" in market


def test_database_supports_ticker_first_layout(market):
    flipped = make_frame({"1101": market.bars("1101").close}).swaplevel(axis=1).sort_index(axis=1)
    db = Database(flipped)
    assert db.bars("1101") is not None
    np.testing.assert_allclose(db.bars("1101").close, market.bars("1101").close)


def test_bars_fill_gaps_like_the_original_loader():
    """收盤價有值、開高低缺值時用前後值補；成交量缺值補 0；收盤價缺值的日子整列丟掉。"""
    frame = make_frame({"1101": np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0])})
    frame.loc[frame.index[0], [("Open", "1101.TW"), ("Volume", "1101.TW")]] = np.nan
    frame.loc[frame.index[2], ("Close", "1101.TW")] = np.nan
    bars = Database(frame).bars("1101")
    assert len(bars) == 5
    assert bars.open[0] == bars.open[1]          # 第一天缺開盤價 → 用後面補（bfill）
    assert bars.volume[0] == 0                   # 缺成交量 → 0


@pytest.mark.parametrize("unit", ["s", "ms", "us", "ns"])
def test_queries_with_microsecond_timestamps_work_on_any_index_unit(unit):
    """真實資料庫的日期索引是 datetime64[s]；用 Timestamp.now() 查詢曾經因無法無損轉換而報錯。"""
    frame = make_frame({"1101": np.linspace(10, 20, 400)}, start="2024-01-01")
    frame.index = frame.index.as_unit(unit)
    db = Database(frame)
    now = pd.Timestamp.now()
    assert db.bars("1101", now - pd.DateOffset(years=1)) is not None or db.latest_date < now - pd.DateOffset(years=1)
    assert db.bars("1101", pd.Timestamp("2024-06-03 13:45:12.345678"), now) is not None


def test_bars_range_is_inclusive_and_date_sorted(market):
    bars = market.bars("1101", "2024-03-01", "2024-03-29")
    assert bars.dates[0] >= pd.Timestamp("2024-03-01") and bars.dates[-1] <= pd.Timestamp("2024-03-29")
    assert bars.dates.is_monotonic_increasing
    assert market.bars("1101", "2030-01-01") is None


def test_database_rejects_flat_columns():
    with pytest.raises(ValueError):
        Database(pd.DataFrame({"a": [1, 2]}))


def test_universe_filters_by_industry(market):
    uni = Universe(names={"1101": "甲"}, industry_of={"1101": "水泥", "2002": "鋼鐵"})
    assert uni.codes(market, "水泥") == ["1101"]
    assert set(uni.codes(market, "全部")) == set(market.codes)
    assert uni.industry_options() == ["全部", "水泥", "鋼鐵"]
    assert Universe().codes(market, "水泥") == market.codes  # 沒有對照表時不篩選


def test_load_universe_reads_common_csv_encodings(tmp_path):
    text = "code,name,market,industry\n2330,台積電,上市,半導體業\n0050,元大台灣50,上市,ETF\n"
    for encoding in ("utf-8", "utf-8-sig", "cp950"):
        path = tmp_path / f"{encoding}.csv"
        path.write_bytes(text.encode(encoding))
        uni = load_universe(path)
        assert uni.problem == "" and uni.name("2330") == "台積電", encoding
        assert uni.industry_options() == ["全部", "ETF", "半導體業"]
    assert load_universe(tmp_path / "utf-8-sig.csv").names["0050"] == "元大台灣50"  # 代號的前導 0 不能被吃掉


def test_load_universe_explains_what_is_wrong(tmp_path):
    assert "找不到" in load_universe(tmp_path / "nope.csv").problem
    bad = tmp_path / "bad.csv"
    bad.write_text("股票代號,名稱\n2330,台積電\n", encoding="utf-8")
    problem = load_universe(bad).problem
    assert "缺少欄位" in problem and "code" in problem and "股票代號" in problem


def test_disk_cache_roundtrip_and_invalidation(tmp_path):
    db_file = tmp_path / "db.pkl"
    db_file.write_bytes(b"x")
    cache = DiskCache(tmp_path / "cache", depends_on=db_file)

    assert cache.load("k") is None
    cache.save("k", {"a": [1, 2, 3]})
    assert cache.load("k") == {"a": [1, 2, 3]}
    assert [e.name for e in cache.entries()] == ["k"]
    assert not cache.entries()[0].stale

    later = time.time() + 10  # 資料庫比快取新 → 快取過期
    os.utime(db_file, (later, later))
    assert cache.load("k") is None
    assert cache.entries()[0].stale

    cache.delete("k")
    assert cache.entries() == []


def test_disk_cache_survives_corrupt_file(tmp_path):
    cache = DiskCache(tmp_path)
    cache.save("k", 1)
    (tmp_path / "k.pkl").write_bytes(b"not a pickle")
    assert cache.load("k") is None


def test_parse_isin_table():
    table = pd.DataFrame(
        [
            ["有價證券代號及名稱", "ISIN"],
            ["1101　台泥", "x"],
            ["2330　台積電", "x"],
            ["030001　某權證", "x"],   # 6 碼：排除
            ["股票", "x"],                 # 分類列（沒有全形空白）：排除
        ]
    )
    assert parse_codes(table, ".TW") == ["1101.TW", "2330.TW"]
