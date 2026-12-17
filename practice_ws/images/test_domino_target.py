import unittest
import numpy as np
if __package__:
    from .test_domino_target_impl import find_dominoes, Target
else:
    from test_domino_target_impl import find_dominoes, Target


class DetectionTest(unittest.TestCase):
    def test_mixed(self):
        img = np.zeros((100, 160, 3), np.uint8)
        img[10:31, 10:21, 2] = 255
        img[20:61, 40:61, 1] = 255
        img[10:61, 80:111, 0] = 255
        img[30:51, 130:141] = (10, 0, 255)
        self.assertEqual(find_dominoes(img, "red"),
                         [Target(15, 20, 231), Target(135, 40, 231)])
        self.assertEqual(find_dominoes(img, "green"), [Target(50, 40, 861)])
        self.assertEqual(find_dominoes(img, "blue"), [Target(95, 35, 1581)])

    def test_missing_and_noise(self):
        img = np.zeros((100, 160, 3), np.uint8)
        img[0, 0, 2] = 255
        self.assertEqual(find_dominoes(img, "red"), [])
        self.assertEqual(find_dominoes(img, "green"), [])


if __name__ == "__main__":
    unittest.main()
