import unittest

import numpy as np

from app.services import copy_move, preprocessing
from tests.helpers import copy_move_image, demo_bytes, noisy_scene


class CopyMoveTests(unittest.TestCase):
    def test_detects_duplicated_region(self):
        forged, truth = copy_move_image()
        res = copy_move.run(preprocessing.prepare(forged))
        self.assertTrue(res["detected"])
        self.assertGreaterEqual(res["inliers"], 8)
        self.assertGreater(res["score"], 50)
        self.assertGreater(res["keypoints"], 100)
        flagged = res["mask"] > 0
        recall = (flagged & (truth > 0)).sum() / (truth > 0).sum()
        self.assertGreater(recall, 0.4)
        t = res["transforms"][0]
        self.assertAlmostEqual(abs(t["dx"]), 200, delta=8)       # 220 - 20 px shift
        self.assertAlmostEqual(t["dy"], 0, delta=8)
        self.assertAlmostEqual(t["scale"], 1.0, delta=0.03)
        self.assertEqual(res["match_visualization"].shape, forged.shape)

    def test_no_detection_on_untouched_image(self):
        res = copy_move.run(preprocessing.prepare(noisy_scene()))
        self.assertFalse(res["detected"])
        self.assertEqual(res["score"], 0.0)
        self.assertEqual(int((res["map"] > 0).sum()), 0)

    def test_featureless_image_is_handled(self):
        flat = np.full((200, 200, 3), 127, np.uint8)
        res = copy_move.run(preprocessing.prepare(flat))
        self.assertFalse(res["detected"])
        self.assertTrue(res["notes"])

    def test_demo_copy_move(self):
        import cv2
        for kind, expected in (("manipulated", True), ("original", False)):
            img = cv2.imdecode(np.frombuffer(demo_bytes("copy_move", kind), np.uint8), 1)
            self.assertEqual(copy_move.run(preprocessing.prepare(img))["detected"], expected, kind)


if __name__ == "__main__":
    unittest.main()
