import argparse
from pathlib import Path
import sys

import cv2  # openCVライブラリのインポート
import numpy as np  # numpyライブラリのインポート
from cv2 import aruco, imread, imwrite

##　↓↓↓↓↓↓↓inRangeWrap, calc_centroidは変更しないでください↓↓↓↓↓↓
# inRangeを色相が0付近や180付近の色へ対応する形へ修正
def inRangeWrap(hsv, lower, upper):
    if lower[0] <= upper[0]:
        return cv2.inRange(hsv, lower, upper)
    else:
        # 180をまたぐ場合
        lower1 = np.array([0, lower[1], lower[2]])
        upper1 = np.array([upper[0], upper[1], upper[2]])
        lower2 = lower
        upper2 = np.array([179, upper[1], upper[2]])
        return cv2.bitwise_or(
            cv2.inRange(hsv, lower1, upper1),
            cv2.inRange(hsv, lower2, upper2)
        )
    
def calc_centroid(mask):
    M = cv2.moments(mask)
    if M["m00"] != 0:
        # 重心座標を計算SS
        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])
        s = np.count_nonzero(mask)/(mask.shape[0]*mask.shape[1])
        return cx, cy, s
    else:
        return None   
##　↑↑↑↑↑↑↑inRangeWrap, calc_centroidは変更しないでください↑↑↑↑↑↑↑

def d_orange(img):
    # 画像の読み込み
    draw_img = img.copy() # 元データを書き換えないようにコピーを作成
    # HSVに変換（色指定はRGBよりHSVの方が扱いやすい）
    hsv_img = cv2.cvtColor(draw_img, cv2.COLOR_BGR2HSV)

    # HSV空間での抽出範囲
    ## ボール
    lower = np.array([4, 150, 0]) # 色相, 彩度, 明度 の下限
    upper = np.array([8, 255, 255]) # 色相, 彩度, 明度 の上限

    # 指定範囲に入る画素を抽出（白が該当部分）
    mask = inRangeWrap(hsv_img, lower, upper)
    
    try:
        x, y, s = calc_centroid(mask)
        print(f"{s=}")
        return x, y
    except TypeError:
        return None

def d_red(img):
    # d_orangeをもとに自作してください。
    # 自作する際は、下の"pass"を消して記述すること
    pass

def d_blue(img):
    # 自作する際は、下の"pass"を消して記述すること
    pass

def d_green(img):
    # 自作する際は、下の"pass"を消して記述すること
    pass

def d_circle(img):
    # 画像読み込み
    draw_img = img.copy()

    # 前処理（グレースケール＋ぼかし）
    gray = cv2.cvtColor(draw_img, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 5)  # ノイズ低減

    # 円検出（HoughCircles）
    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT,
        dp=1.2, minDist=30,
        param1=100, param2=50,   
        minRadius=10, maxRadius=40  
    )
    # マスク作成（検出円を塗りつぶし）
    mask = np.zeros(gray.shape, dtype=np.uint8)
    if circles is not None:
        circles = np.round(circles[0]).astype(int)
        for x, y, r in circles:
            cv2.circle(mask, (x, y), r, 255, -1)     # マスク（白塗り）
            break

    x, y, s = calc_centroid(mask)
    print(f"{s=}")
    if x and y:
        return x, y
    else:
        return None


# ドミノの色識別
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
