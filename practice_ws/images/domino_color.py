"""ドミノ画像から赤・緑・青を識別する。"""

import argparse
from pathlib import Path
import sys

import cv2
import numpy as np


# OpenCV の色相は 0〜179。赤は色相の両端にまたがる。
HUE_RANGES = {
    "red": ((0, 10), (170, 179)),
    "green": ((40, 85),),
    "blue": ((100, 135),),
}
# 灰色や青みがかった背景、黒に近い画素を除く。
MIN_SATURATION = 128
MIN_VALUE = 25
MIN_AREA_RATIO = 0.001


def detect_domino_color(image: np.ndarray) -> str | None:
    """BGR画像から最も大きい色領域を探し、該当領域がなければ None を返す。"""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    height, width = hsv.shape[:2]
    best_color = None
    best_area = 0

    for color, ranges in HUE_RANGES.items():
        mask = np.zeros((height, width), dtype=np.uint8)
        for hue_min, hue_max in ranges:
            mask |= cv2.inRange(
                hsv,
                (hue_min, MIN_SATURATION, MIN_VALUE),
                (hue_max, 255, 255),
            )

        _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        # ラベル 0 は背景。画像全体に散らばる小さな色ノイズを合計しない。
        area = stats[1:, cv2.CC_STAT_AREA].max(initial=0)
        if area > best_area:
            best_color = color
            best_area = area

    if best_area < height * width * MIN_AREA_RATIO:
        return None
    return best_color


def main() -> int:
    parser = argparse.ArgumentParser(description="ドミノ画像の色を識別します。")
    parser.add_argument(
        "images",
        nargs="*",
        type=Path,
        help="画像ファイルのパス。省略時は imgs/domino*.png を処理します。",
    )
    args = parser.parse_args()
    image_paths = args.images or sorted(Path(__file__).resolve().parent.glob("imgs/domino*.png"))
    if not image_paths:
        parser.error("処理するドミノ画像が見つかりません。")

    exit_code = 0
    for path in image_paths:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            print(f"画像を読み込めません: {path}", file=sys.stderr)
            exit_code = 1
            continue

        print(f"{path.name}: {detect_domino_color(image) or 'unknown'}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
