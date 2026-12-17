"""旧コマンドと既存のインポート用。色認識の本体は my_dtcs.py。"""
if __package__:
    from .my_dtcs import (HUE_RANGES, MIN_SATURATION, MIN_VALUE, MIN_AREA_RATIO,
                          detect_domino_color, main)
else:
    from my_dtcs import (HUE_RANGES, MIN_SATURATION, MIN_VALUE, MIN_AREA_RATIO,
                         detect_domino_color, main)

if __name__ == "__main__":
    raise SystemExit(main())
