"""指定色の連結領域を検出。例: python test_domino_target_impl.py red imgs/domino_red.png"""
import argparse
from typing import NamedTuple
import cv2

if __package__:
    from . import domino_color as colors
else:
    import domino_color as colors


class Target(NamedTuple):
    x: int
    y: int
    area_px: int


def find_dominoes(image, color: str) -> list[Target]:
    """BGR画像の左上原点、右が+x、下が+y。重心はpx。未検出は空リスト。
    左から順に返す。接触してつながった同色領域は1候補になる。
    """
    if color not in colors.HUE_RANGES:
        raise ValueError("color must be red, green or blue")
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask = None
    for lo, hi in colors.HUE_RANGES[color]:
        part = cv2.inRange(hsv, (lo, colors.MIN_SATURATION, colors.MIN_VALUE),
                           (hi, 255, 255))
        mask = part if mask is None else cv2.bitwise_or(mask, part)
    count, _, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
    results = []
    for i in range(1, count):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area >= colors.MIN_AREA_RATIO * mask.size:
            x, y = centers[i]
            results.append(Target(round(float(x)), round(float(y)), area))
    return sorted(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("color", choices=colors.HUE_RANGES)
    parser.add_argument("image")
    args = parser.parse_args()
    image = cv2.imread(args.image)
    if image is None:
        parser.error("画像を読み込めません")
    print(find_dominoes(image, args.color))
