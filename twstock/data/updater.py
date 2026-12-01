"""下載全台股（上市 + 上櫃）OHLCV 並存成資料庫。

    python -m twstock.data.updater              # 已有資料庫：只補到今天；沒有：從 2015-01-01 完整下載
    python -m twstock.data.updater --full       # 整個重新下載
    python -m twstock.data.updater --start 2020-01-01 --full

下載失敗的批次會重試；失敗比例過高時不會覆蓋既有資料庫。
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
import warnings
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

from twstock.config import DB_PATH
from twstock.data.demo import DEMO_FLAG_NAME

log = logging.getLogger("twstock.updater")

# 證交所 ISIN 公告頁：strMode=2 上市、strMode=4 上櫃
ISIN_SOURCES = {
    "https://isin.twse.com.tw/isin/C_public.jsp?strMode=2": ".TW",
    "https://isin.twse.com.tw/isin/C_public.jsp?strMode=4": ".TWO",
}
REQUIRED_FIELDS = {"Open", "High", "Low", "Close", "Volume"}


def parse_codes(table: pd.DataFrame, suffix: str) -> list[str]:
    """從 ISIN 表格取出 4 位數股票代號，加上 yfinance 的市場後綴。"""
    table = table.copy()
    table.columns = table.iloc[0]
    table = table.iloc[1:]
    codes = []
    for item in table["有價證券代號及名稱"].astype(str):
        if "　" not in item:  # 全形空白分隔「代號　名稱」
            continue
        code = item.split("　")[0].strip()
        if len(code) == 4:
            codes.append(f"{code}{suffix}")
    return codes


def _read_isin(url: str) -> pd.DataFrame:
    """讀取 ISIN 頁面。

    證交所的憑證在部分 Python/OpenSSL 版本會驗證失敗；只有在這個網址驗證失敗時，
    才對「這一次請求」關閉驗證，其他連線一律維持驗證。
    """
    try:
        resp = requests.get(url, timeout=30)
    except requests.exceptions.SSLError:
        log.warning("憑證驗證失敗，僅對 %s 改用不驗證模式", url)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            resp = requests.get(url, timeout=30, verify=False)  # noqa: S501
    resp.raise_for_status()
    html = resp.content.decode("cp950", errors="replace")
    return pd.read_html(StringIO(html))[0]


def fetch_codes() -> list[str]:
    codes: list[str] = []
    for url, suffix in ISIN_SOURCES.items():
        try:
            codes += parse_codes(_read_isin(url), suffix)
        except Exception:  # 網路、解析錯誤種類很多；單一來源失敗不應中斷
            log.exception("無法取得股票清單：%s", url)
    return sorted(set(codes))


def _download_group(tickers: list[str], start: str, end: str, retries: int) -> pd.DataFrame | None:
    import yfinance as yf  # 延遲載入：只有更新資料時才需要

    for attempt in range(1, retries + 1):
        try:
            df = yf.download(tickers, start=start, end=end, progress=False, auto_adjust=True)
            if df is not None and not df.empty:
                keep = df.columns.get_level_values(0).isin(REQUIRED_FIELDS)
                return df.loc[:, keep]
            log.warning("第 %d 次嘗試：回傳空資料（%s…）", attempt, tickers[0])
        except Exception as exc:
            log.warning("第 %d 次嘗試失敗（%s…）：%s", attempt, tickers[0], exc)
        time.sleep(2**attempt)
    return None


def _download_all(codes, start, end, group_size, pause, retries):
    groups = [codes[i : i + group_size] for i in range(0, len(codes), group_size)]
    frames, failed = [], []
    for n, group in enumerate(groups, start=1):
        log.info("下載第 %d / %d 組（%s…）", n, len(groups), group[0])
        df = _download_group(group, start, end, retries)
        if df is None:
            failed.append(n)
        else:
            frames.append(df)
        time.sleep(pause)
    return frames, failed, len(groups)


def _load_existing(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return pd.read_pickle(path)
    except Exception:  # 舊檔壞掉或格式不相容：改成完整下載
        log.exception("讀不到既有資料庫 %s，改為完整下載", path)
        return None


def merge_frames(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """把新下載的資料併進舊資料庫；同一天同一欄位以新資料為準。"""
    new = new.copy()
    new.index = new.index.as_unit(old.index.unit) if hasattr(old.index, "unit") else new.index
    return new.combine_first(old).sort_index()


def update_database(
    start: str = "2015-01-01",
    out_path: Path = DB_PATH,
    group_size: int = 50,
    pause: float = 2.0,
    retries: int = 3,
    max_failed_ratio: float = 0.2,
    full: bool = False,
    overlap_days: int = 7,
) -> Path:
    """更新資料庫，抓到「今天」為止。

    已有資料庫時只補下載最近的資料（從最新日期往前 overlap_days 天，修正近期的補值或除權息調整）；
    新上市的股票會從 start 起完整下載。full=True 則整個重新下載。
    """
    codes = fetch_codes()
    if not codes:
        raise RuntimeError("無法取得任何股票代碼，請檢查網路連線")
    log.info("取得 %d 檔股票代碼", len(codes))

    # yfinance 的 end 不含當天，所以設成明天才會包含今日資料
    end = (date.today() + timedelta(days=1)).isoformat()
    existing = None if full else _load_existing(out_path)

    if existing is None:
        frames, failed, total = _download_all(codes, start, end, group_size, pause, retries)
        old = None
    else:
        known = set(existing.columns.get_level_values(1))
        inc_start = (existing.index.max() - pd.Timedelta(days=overlap_days)).date().isoformat()
        log.info("既有資料庫最新日期 %s，從 %s 開始補到 %s", existing.index.max().date(), inc_start, date.today())
        frames, failed, total = _download_all([c for c in codes if c in known], inc_start, end, group_size, pause, retries)
        fresh = [c for c in codes if c not in known]
        if fresh:
            log.info("%d 檔新股票，從 %s 完整下載", len(fresh), start)
            f2, x2, t2 = _download_all(fresh, start, end, group_size, pause, retries)
            frames, failed, total = frames + f2, failed + [f"新{n}" for n in x2], total + t2
        old = existing

    if not frames or len(failed) / max(total, 1) > max_failed_ratio:
        raise RuntimeError(f"失敗的批次過多（{len(failed)}/{total}），已保留舊資料庫")

    final = pd.concat(frames, axis=1, sort=True)
    final = final.loc[:, ~final.columns.duplicated()]
    if old is not None:
        final = merge_frames(old, final)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".tmp")
    final.to_pickle(tmp)
    os.replace(tmp, out_path)  # 成功才取代，避免留下半成品
    (out_path.parent / DEMO_FLAG_NAME).unlink(missing_ok=True)  # 已換成真實資料，移除「模擬資料」標記

    n_stocks = final.columns.get_level_values(1).nunique()
    latest = final.index[-1].date()
    log.info("完成：%d 檔，最新日期 %s，存於 %s", n_stocks, latest, out_path)
    if latest < date.today():
        log.info("最新資料是 %s：今天若是休市日，或收盤資料尚未更新，這是正常的。", latest)
    if failed:
        log.warning("下載失敗的批次：%s（這些股票這次沒有更新）", failed)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="更新台股 OHLCV 資料庫")
    parser.add_argument("--start", default="2015-01-01", help="起始日期 YYYY-MM-DD")
    parser.add_argument("--full", action="store_true", help="忽略既有資料庫，整個重新下載")
    parser.add_argument("--out", type=Path, default=DB_PATH, help="輸出檔案路徑")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        update_database(start=args.start, out_path=args.out, full=args.full)
    except RuntimeError as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
