import numpy as np
import pandas as pd

from conftest import make_frame
from twstock.data import updater


def _setup(monkeypatch, old, fresh_by_start):
    calls = []
    monkeypatch.setattr(updater, "fetch_codes", lambda: ["1101.TW", "2002.TW", "5005.TW"])
    monkeypatch.setattr(updater.time, "sleep", lambda s: None)

    def fake_download(tickers, start, end, retries):
        calls.append((tuple(tickers), start))
        return fresh_by_start(tickers, start)

    monkeypatch.setattr(updater, "_download_group", fake_download)
    return calls


def test_incremental_update_appends_new_days_and_new_stocks(tmp_path, monkeypatch):
    old = make_frame({"1101": np.full(10, 50.0), "2002": np.full(10, 20.0)}, start="2025-01-01")
    out = tmp_path / "db.pkl"
    old.to_pickle(out)

    def fresh(tickers, start):
        codes = [t.split(".")[0] for t in tickers]
        n = 12 if "5005" in codes else 5  # 新股票完整歷史；舊股票只補最近幾天
        frame = make_frame({c: np.full(n, 99.0) for c in codes}, start="2025-01-06" if n == 5 else "2024-12-20")
        return frame

    calls = _setup(monkeypatch, old, fresh)
    updater.update_database(out_path=out, pause=0, start="2024-12-20")

    final = pd.read_pickle(out)
    assert set(final.columns.get_level_values(1)) == {"1101.TW", "2002.TW", "5005.TW"}
    assert final.index.is_monotonic_increasing and not final.index.has_duplicates
    assert final.index.min() <= pd.Timestamp("2024-12-20") and final.index.max() >= pd.Timestamp("2025-01-10")
    assert final.loc["2025-01-02", ("Close", "1101.TW")] in (50.0, 99.0)
    # 舊股票只從「最新日期 − 7 天」補；新股票從 start 完整下載
    starts = {c[0]: c[1] for c in calls}
    assert starts[("1101.TW", "2002.TW")] == "2025-01-07"
    assert starts[("5005.TW",)] == "2024-12-20"


def test_full_flag_ignores_existing_db(tmp_path, monkeypatch):
    out = tmp_path / "db.pkl"
    make_frame({"1101": np.full(5, 1.0)}).to_pickle(out)
    calls = _setup(monkeypatch, None, lambda t, s: make_frame({x.split(".")[0]: np.full(3, 7.0) for x in t}))
    updater.update_database(out_path=out, pause=0, full=True, start="2020-01-01")
    assert all(start == "2020-01-01" for _, start in calls)
    assert len(pd.read_pickle(out)) == 3


def test_merge_prefers_new_values_for_overlapping_days():
    old = make_frame({"1101": np.full(6, 10.0)}, start="2025-01-01")
    new = make_frame({"1101": np.full(5, 11.0)}, start="2025-01-06")
    merged = updater.merge_frames(old, new)
    assert merged.loc["2025-01-06", ("Close", "1101.TW")] == 11.0
    assert merged.loc["2025-01-02", ("Close", "1101.TW")] == 10.0
    assert len(merged) == 8
