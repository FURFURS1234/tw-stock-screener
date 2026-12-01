"""圖片 → 走勢向量 → 全市場搜尋，整條流程。"""
import numpy as np
from PIL import Image

from conftest import make_frame
from twstock.analysis.pattern import build_windows, fit_overlay, image_to_pattern, search
from twstock.config import ROOT
from twstock.data.store import Database


def test_v_preset_finds_v_shaped_stock():
    n, x = 260, np.arange(260)
    # 前面小幅震盪，最後 20 天走出 V 字：先跌到 50 再回到 60
    flat = 60.0 + np.sin(x[: n - 20]) * 0.3
    v_leg = 50 + np.abs(np.linspace(-10, 10, 20))
    close_v = np.concatenate([flat, v_leg])

    db = Database(make_frame({
        "1111": close_v,
        "2222": 50 + 0.2 * x,                    # 單調上升
        "3333": 150 - 0.2 * x,                   # 單調下跌
    }))
    image = np.array(Image.open(ROOT / "assets" / "patterns" / "V型反轉.png").convert("RGB"))
    pattern = image_to_pattern(image, 20)

    last_day = db.latest_date
    index = build_windows(db, db.codes, last_day - np.timedelta64(30, "D"), last_day, window=20)
    matches = search(index, pattern, threshold=0.8)

    assert matches and matches[0].code == "1111"
    overlay = fit_overlay(pattern, matches[0].bars.close)
    assert overlay.shape == matches[0].bars.close.shape
    assert np.corrcoef(overlay, matches[0].bars.close)[0, 1] > 0.8
