"""產生內建的預設線圖（assets/patterns/*.png）。

    python scripts/make_presets.py

圖片規格與手繪畫布一致：深色底、白色筆跡，450×300。
"""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "assets" / "patterns"
W, H, PAD = 450, 300, 30


def _cup_and_handle() -> list[tuple[float, float]]:
    t = np.linspace(0, 1, 40)
    cup = [(0.7 * x, 1 - 0.85 * np.sin(np.pi * x)) for x in t]        # 圓弧杯身
    handle = [(0.7 + 0.1 * x, 1 - 0.18 * np.sin(np.pi * x)) for x in np.linspace(0, 1, 10)]
    rise = [(0.8 + 0.2 * x, 1 - 0.02 - 0.18 * x) for x in np.linspace(0, 1, 6)]
    return cup + handle + rise


# 座標為 (x, y)，皆在 0~1，y 越大代表價格越高
SHAPES: dict[str, list[tuple[float, float]]] = {
    "V型反轉": [(0, 1), (0.5, 0), (1, 0.9)],
    "W底": [(0, 1), (0.25, 0.1), (0.5, 0.6), (0.75, 0.1), (1, 0.95)],
    "M頭": [(0, 0), (0.25, 0.9), (0.5, 0.4), (0.75, 0.9), (1, 0.05)],
    "穩定上升": [(0, 0), (0.3, 0.25), (0.4, 0.2), (0.7, 0.65), (0.8, 0.6), (1, 1)],
    "盤整後突破": [(0, 0.4), (0.2, 0.45), (0.4, 0.38), (0.6, 0.43), (0.75, 0.42), (0.9, 0.8), (1, 1)],
    "杯柄形態": None,  # 由函式產生
}


def draw(points: list[tuple[float, float]]) -> np.ndarray:
    img = np.full((H, W, 3), 26, dtype=np.uint8)
    xy = np.array(
        [[PAD + x * (W - 2 * PAD), H - PAD - y * (H - 2 * PAD)] for x, y in points], dtype=np.int32
    )
    cv2.polylines(img, [xy], False, (255, 255, 255), 4, lineType=cv2.LINE_AA)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, points in SHAPES.items():
        points = points or _cup_and_handle()
        # cv2.imwrite 不支援非 ASCII 路徑，改用 imencode 寫檔
        ok, buf = cv2.imencode(".png", draw(points))
        assert ok
        (OUT / f"{name}.png").write_bytes(buf.tobytes())
        print("wrote", name)


if __name__ == "__main__":
    main()
