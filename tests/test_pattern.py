import cv2
import numpy as np
import pytest

from twstock.analysis.pattern import (
    Trend, best_score, build_windows, fit_overlay, image_to_pattern, search,
)


def canvas_with_polyline(points, size=(300, 450)):
    img = np.full((*size, 3), 26, dtype=np.uint8)  # 深色畫布 + 白色筆跡
    cv2.polylines(img, [np.array(points, dtype=np.int32)], False, (255, 255, 255), 4)
    return img


def test_rising_stroke_becomes_rising_pattern():
    img = canvas_with_polyline([(10, 280), (440, 20)])
    p = image_to_pattern(img, 20)
    assert len(p) == 20
    assert p.min() == pytest.approx(0, abs=1e-6) and p.max() == pytest.approx(1, abs=1e-6)
    assert p[0] < 0.1 and p[-1] > 0.9
    assert (np.diff(p) > -0.05).all()


def test_light_background_is_handled():
    img = 255 - canvas_with_polyline([(10, 20), (440, 280)])  # 白底黑筆，由左上畫到右下
    p = image_to_pattern(img, 20)
    assert p[0] > 0.9 and p[-1] < 0.1


def test_gap_in_stroke_is_interpolated_by_x_position():
    """筆跡中間斷開時，應依實際 x 座標內插，而不是把斷開的部分壓扁。"""
    img = np.full((300, 450, 3), 26, dtype=np.uint8)
    cv2.line(img, (10, 280), (100, 150), (255, 255, 255), 4)
    cv2.line(img, (350, 150), (440, 20), (255, 255, 255), 4)
    p = image_to_pattern(img, 40)
    middle = p[15:25]
    assert (np.abs(np.diff(middle)) < 0.05).all()  # 斷開處是平滑的直線過渡


def test_blank_image_returns_none():
    assert image_to_pattern(np.zeros((100, 100, 3), np.uint8), 20) is None
    assert image_to_pattern(None, 20) is None


def test_search_finds_rising_stock_first(market):
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    assert index is not None
    assert "4004" not in index.bars  # 平盤股票沒有可用視窗

    rising = np.linspace(0, 1, 20)
    matches = search(index, rising, threshold=0.9)
    codes = {m.code for m in matches}
    assert "1101" in codes                      # 穩定上升的股票一定要找得到
    assert "2002" not in codes                  # 下跌股票相關係數為負
    assert [m.score for m in matches] == sorted((m.score for m in matches), reverse=True)
    assert len({m.code for m in matches}) == len(matches)  # 每檔只出現一次
    assert all(len(m.bars) == 20 for m in matches)


def test_windows_stay_inside_requested_range(market):
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    first_start = index.starts[index.codes == "1101"].min()
    assert index.bars["1101"].dates[first_start] >= np.datetime64("2025-01-01")


def test_trend_filter_works_with_short_search_range(market):
    """搜尋區間只有三個月，仍應能用區間之前的資料計算 100 日均線。"""
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    rising = np.linspace(0, 1, 20)
    bull = search(index, rising, threshold=0.9, trend=Trend.BULL)
    bear = search(index, rising, threshold=0.9, trend=Trend.BEAR)
    assert "1101" in {m.code for m in bull}     # 上升股收盤價站上 20/60/100 日均線
    assert "1101" not in {m.code for m in bear}


def test_flat_pattern_matches_nothing(market):
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    assert search(index, np.zeros(20)) == []


def test_best_score_reports_closest_window_even_below_threshold(market):
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    rising = np.linspace(0, 1, 20)
    best = best_score(index, rising)
    assert 0.9 < best <= 1.0
    assert best_score(index, np.zeros(20)) is None
    # 門檻設得比最高分還高 → 沒有結果，但 best_score 仍能說出差多少
    assert search(index, rising, threshold=best + 1e-4) == []


def test_pattern_length_mismatch_raises(market):
    index = build_windows(market, market.codes, "2025-01-01", "2025-03-31", window=20)
    with pytest.raises(ValueError):
        search(index, np.linspace(0, 1, 10))


def test_fit_overlay_recovers_affine_transform():
    p = np.linspace(0, 1, 20) ** 2
    close = 50 + 8 * p
    np.testing.assert_allclose(fit_overlay(p, close), close, atol=1e-9)
