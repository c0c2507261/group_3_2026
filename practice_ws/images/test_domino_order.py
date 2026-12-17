"""回収順の管理。B地点で設置を確認したときだけ confirm_placed を呼ぶ。"""
from collections import deque

if __package__:
    from .test_domino_target_impl import find_dominoes
    from .domino_color import HUE_RANGES
else:
    from test_domino_target_impl import find_dominoes
    from domino_color import HUE_RANGES


class DominoOrder:
    def __init__(self, order):
        self._pending = deque(order)
        for color in self._pending:
            if color not in HUE_RANGES:
                raise ValueError(f"未対応の色: {color}")

    @property
    def current(self):
        return self._pending[0] if self._pending else None

    def candidates(self, image):
        """現在の色だけを検索。見つからなくても順番は変えない。"""
        return [] if self.current is None else find_dominoes(image, self.current)

    def confirm_placed(self, color):
        if not self._pending or color != self.current:
            raise ValueError("設置した色と回収予定が一致しません")
        self._pending.popleft()
