"""產生「模擬」股價資料，讓人不用下載真實資料就能試用整個應用程式。

    python -m twstock.data.demo            # 寫到資料夾（預設 ./data）
    python -m twstock.data.demo --force    # 覆蓋已存在的資料庫（會刪掉真實資料，請小心）

資料是隨機漫步產生的，價格與真實股票無關，也沒有任何投資參考價值。
寫入時會放一個 demo_data.flag，應用程式側邊欄會標示「模擬資料」；
之後跑 twstock.data.updater 下載真實資料時，這個標記會自動移除。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from twstock.config import DATA_DIR

DEMO_FLAG_NAME = "demo_data.flag"
INDUSTRIES = ["示範電子", "示範傳產", "示範金融", "示範生技"]


def make_demo_frame(n_stocks: int = 60, n_days: int = 1500, seed: int = 42, end=None) -> pd.DataFrame:
    """回傳與 yfinance 相同格式的資料（欄位為 價格欄 × 代號.TW）。"""
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.today().normalize() if end is None else pd.Timestamp(end)
    dates = pd.bdate_range(end=end, periods=n_days)

    columns: dict[tuple[str, str], np.ndarray] = {}
    for i in range(n_stocks):
        ticker = f"{9001 + i}.TW"
        # 每檔股票有自己的漂移與波動，並每隔一段時間切換一次走勢（多頭/盤整/空頭）
        drift = rng.normal(0.0003, 0.0004)
        vol = rng.uniform(0.01, 0.03)
        regimes = np.repeat(rng.normal(drift, 0.0012, n_days // 60 + 1), 60)[:n_days]
        returns = regimes + rng.normal(0, vol, n_days)
        close = rng.uniform(15, 400) * np.exp(np.cumsum(returns))

        open_ = np.roll(close, 1) * (1 + rng.normal(0, 0.004, n_days))
        open_[0] = close[0]
        high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, n_days)))
        low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, n_days)))
        volume = np.round(rng.lognormal(mean=np.log(2_000_000), sigma=0.6, size=n_days), -3)

        for field, values in (("Open", open_), ("High", high), ("Low", low), ("Close", close), ("Volume", volume)):
            columns[(field, ticker)] = values

    frame = pd.DataFrame(columns, index=dates)
    frame.columns = pd.MultiIndex.from_tuples(frame.columns, names=["Price", "Ticker"])
    return frame


def make_demo_universe(n_stocks: int = 60) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "code": [str(9001 + i) for i in range(n_stocks)],
            "name": [f"示範股{i + 1:02d}" for i in range(n_stocks)],
            "market": ["上市"] * n_stocks,
            "industry": [INDUSTRIES[i % len(INDUSTRIES)] for i in range(n_stocks)],
        }
    )


def write_demo(out_dir: Path = DATA_DIR, force: bool = False, **kwargs) -> Path:
    out_dir = Path(out_dir)
    db_path = out_dir / "taiwan_stocks_data.pkl"
    if db_path.exists() and not force:
        raise FileExistsError(f"{db_path} 已存在。要覆蓋請加上 --force（會刪掉現有資料庫）。")

    out_dir.mkdir(parents=True, exist_ok=True)
    n_stocks = kwargs.get("n_stocks", 60)
    make_demo_frame(**kwargs).to_pickle(db_path)
    make_demo_universe(n_stocks).to_csv(out_dir / "tw_stock_all_merged.csv", index=False)
    (out_dir / DEMO_FLAG_NAME).write_text("這個資料夾內是模擬資料，不是真實股價。\n", encoding="utf-8")
    return db_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="產生模擬股價資料")
    parser.add_argument("--out", type=Path, default=DATA_DIR, help="輸出資料夾")
    parser.add_argument("--force", action="store_true", help="覆蓋已存在的資料庫")
    args = parser.parse_args(argv)
    try:
        path = write_demo(args.out, args.force)
    except FileExistsError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"已產生模擬資料：{path}")
    print("啟動：streamlit run app.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
