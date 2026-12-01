import random

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from twstock.analysis import kd, pattern, quiz, sharpe
from twstock.analysis.pattern import image_to_pattern
from twstock.config import ROOT
from twstock.data.demo import DEMO_FLAG_NAME, main, make_demo_frame, write_demo
from twstock.data.store import Database, load_database, load_universe


def test_demo_frame_has_valid_prices_and_is_deterministic():
    a, b = make_demo_frame(n_stocks=5, n_days=300, seed=1, end="2026-01-30"), make_demo_frame(5, 300, 1, "2026-01-30")
    pd.testing.assert_frame_equal(a, b)
    assert (a["Close"] > 0).all().all()
    assert (a["High"].to_numpy() >= a["Low"].to_numpy()).all()
    assert (a["High"].to_numpy() >= a["Close"].to_numpy()).all() and (a["Low"].to_numpy() <= a["Close"].to_numpy()).all()


def test_write_demo_refuses_to_overwrite_a_real_database(tmp_path):
    (tmp_path / "taiwan_stocks_data.pkl").write_bytes(b"real data")
    with pytest.raises(FileExistsError):
        write_demo(tmp_path)
    assert (tmp_path / "taiwan_stocks_data.pkl").read_bytes() == b"real data"   # 原檔沒被動到
    assert main(["--out", str(tmp_path)]) == 1
    assert write_demo(tmp_path, force=True).stat().st_size > 100


def test_demo_data_drives_every_feature(tmp_path):
    """示範資料必須能跑完四個功能，否則別人 clone 下來第一眼就是錯誤。"""
    write_demo(tmp_path, n_stocks=30, n_days=500)
    assert (tmp_path / DEMO_FLAG_NAME).exists()

    db = load_database(tmp_path / "taiwan_stocks_data.pkl")
    uni = load_universe(tmp_path / "tw_stock_all_merged.csv")
    assert isinstance(db, Database) and len(db.codes) == 30
    assert uni.name("9001") == "示範股01" and len(uni.industry_options()) == 5

    assert kd.scan(db, db.codes, 9)
    assert not sharpe.rank(db, db.codes, uni.names, db.latest_date - pd.DateOffset(years=1), db.latest_date).empty
    assert quiz.draw_question(db, random.Random(0), now=db.latest_date + pd.DateOffset(years=2)) is not None

    index = pattern.build_windows(db, db.codes, db.latest_date - pd.Timedelta(days=200), db.latest_date, 20)
    img = np.array(Image.open(ROOT / "assets" / "patterns" / "穩定上升.png").convert("RGB"))
    assert pattern.search(index, image_to_pattern(img, 20), threshold=0.8)
