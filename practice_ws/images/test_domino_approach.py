import unittest
import numpy as np
if __package__:
    from .test_domino_approach_impl import command
else:
    from test_domino_approach_impl import command


class ApproachTest(unittest.TestCase):
    def test_control(self):
        img = np.zeros((100,200,3),np.uint8)
        img[30:71,90:111,2] = 255
        depth = np.full((100,200),.6)
        def run(x=0):
            return command(np.roll(img,x,axis=1),depth,"red",.30)
        self.assertGreater(run(-50)[3],0)
        self.assertLess(run(50)[3],0)
        self.assertGreater(run()[2],0)
        self.assertEqual(command(img,depth,"blue",.30)[2:],(0.,0.))
        for value,state in [(.30,"arrived"),(.20,"too_close"),(0,"invalid_depth"),
                            (np.nan,"invalid_depth")]:
            depth.fill(value)
            self.assertEqual(run()[0],state)
            self.assertEqual(run()[2:],(0.,0.))
