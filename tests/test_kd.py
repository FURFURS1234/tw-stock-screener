import numpy as np

from twstock.analysis.kd import compute_kd, filter_by_gap, scan


def reference_kd(high, low, close, n):
    """逐日迴圈的教科書算法，作為對照。"""
    k_prev = d_prev = 50.0
    k_out, d_out = [], []
    for i in range(n - 1, len(close)):
        hh, ll = high[i - n + 1 : i + 1].max(), low[i - n + 1 : i + 1].min()
        rsv = 50.0 if hh == ll else (close[i] - ll) / (hh - ll) * 100
        k_prev = k_prev * 2 / 3 + rsv / 3
        d_prev = d_prev * 2 / 3 + k_prev / 3
        k_out.append(k_prev)
        d_out.append(d_prev)
    return np.array(k_out), np.array(d_out)


def test_matches_reference_implementation():
    rng = np.random.default_rng(1)
    close = 100 + np.cumsum(rng.normal(0, 1, 200))
    high, low = close + rng.uniform(0, 1, 200), close - rng.uniform(0, 1, 200)
    k, d = compute_kd(high, low, close, 9)
    ref_k, ref_d = reference_kd(high, low, close, 9)
    assert np.isnan(k[:8]).all()
    np.testing.assert_allclose(k[8:], ref_k)
    np.testing.assert_allclose(d[8:], ref_d)


def test_flat_prices_stay_at_50():
    flat = np.full(30, 10.0)
    k, d = compute_kd(flat, flat, flat, 9)
    np.testing.assert_allclose(k[8:], 50.0)
    np.testing.assert_allclose(d[8:], 50.0)


def test_too_short_returns_nan():
    k, d = compute_kd(np.ones(5), np.ones(5), np.ones(5), 9)
    assert np.isnan(k).all() and np.isnan(d).all()


def test_scan_skips_halted_stocks():
    """停止交易（成交量 0、價格不動）的股票 K=D=50，不應出現在掃描結果。"""
    from conftest import make_frame
    from twstock.data.store import Database

    rng = np.random.default_rng(3)
    frame = make_frame({"1111": 50 + np.cumsum(rng.normal(0, 1, 80)), "2222": 50 + np.cumsum(rng.normal(0, 1, 80))})
    halted = ("Volume", "2222.TW")
    frame[halted] = 5_000_000.0
    frame.iloc[-12:, frame.columns.get_loc(halted)] = 0.0
    for field in ("Open", "High", "Low", "Close"):
        frame.iloc[-12:, frame.columns.get_loc((field, "2222.TW"))] = 20.0
    db = Database(frame)
    assert [h.code for h in scan(db, db.codes, 9)] == ["1111"]


def test_scan_sorted_and_filtered(market):
    hits = scan(market, market.codes, period=9)
    assert [h.abs_diff for h in hits] == sorted(h.abs_diff for h in hits)
    assert all(len(h.bars) == len(h.k_line) == 60 for h in hits)
    narrow = filter_by_gap(hits, 0, 1)
    assert all(h.abs_diff <= 1 for h in narrow)
    assert len(narrow) <= len(hits)
