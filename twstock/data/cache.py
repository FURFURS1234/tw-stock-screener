"""磁碟快取：把耗時的計算結果存成檔案，重開程式也不用重算。

快取是否過期，以「資料庫檔案的修改時間」判斷：資料庫比快取新，就視為過期。
快取內容用 pickle 存放，只讀自己寫入的檔案，不要把別人給的 .pkl 放進快取資料夾。
"""
from __future__ import annotations

import json
import logging
import os
import pickle
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    name: str
    saved_at: str
    size_mb: float
    stale: bool


class DiskCache:
    def __init__(self, directory: Path, depends_on: Path | None = None):
        self.directory = Path(directory)
        self.depends_on = Path(depends_on) if depends_on else None

    # ── 內部 ──────────────────────────────────────────
    @staticmethod
    def _safe(name: str) -> str:
        return re.sub(r"[^\w\-.]+", "_", name)

    def _pkl(self, name: str) -> Path:
        return self.directory / f"{self._safe(name)}.pkl"

    def _meta(self, name: str) -> Path:
        return self.directory / f"{self._safe(name)}.json"

    def _is_stale(self, path: Path) -> bool:
        if self.depends_on is None or not self.depends_on.exists():
            return False
        return path.stat().st_mtime < self.depends_on.stat().st_mtime

    # ── 公開 API ──────────────────────────────────────
    def load(self, name: str):
        """命中且未過期時回傳內容，否則回傳 None。"""
        path = self._pkl(name)
        if not path.exists() or self._is_stale(path):
            return None
        try:
            with path.open("rb") as f:
                return pickle.load(f)
        except Exception:  # 檔案損毀或類別已更名，一律當作未命中
            log.warning("快取 %s 讀取失敗，將重新計算", name, exc_info=True)
            return None

    def save(self, name: str, obj) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self._pkl(name)
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as f:
            pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)  # 原子替換，避免寫到一半被讀到
        self._meta(name).write_text(
            json.dumps({"saved_at": datetime.now().isoformat(timespec="seconds")}),
            encoding="utf-8",
        )

    def entries(self) -> list[CacheEntry]:
        if not self.directory.exists():
            return []
        result = []
        for path in sorted(self.directory.glob("*.pkl")):
            meta = path.with_suffix(".json")
            try:
                saved_at = json.loads(meta.read_text(encoding="utf-8"))["saved_at"]
            except (OSError, KeyError, ValueError):
                saved_at = datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
            result.append(
                CacheEntry(
                    name=path.stem,
                    saved_at=saved_at,
                    size_mb=round(path.stat().st_size / 1024 / 1024, 1),
                    stale=self._is_stale(path),
                )
            )
        return result

    def delete(self, name: str) -> None:
        for path in (self._pkl(name), self._meta(name)):
            path.unlink(missing_ok=True)

    def clear(self) -> None:
        for entry in self.entries():
            self.delete(entry.name)
