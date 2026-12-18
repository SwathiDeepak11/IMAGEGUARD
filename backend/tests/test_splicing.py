import unittest

import cv2
import numpy as np

from app.services import preprocessing, splicing
from tests.helpers import demo_bytes, noisy_scene


def _decode(b):
    return cv2.imdecode(np.frombuffer(b, np.uint8), 1)


class SplicingTests(unittest.TestCase):
    def test_returns_maps_for_every_clue(self):
        res = splicing.run(preprocessing.prepare(noisy_scene()))
        self.assertEqual(set(res["maps"]), set(splicing.METHOD_INFO))
        h, w = 320, 480
        self.assertEqual(res["heat"].shape, (h, w))
        for m in res["maps"].values():
            self.assertEqual(m.shape, (h, w))
            self.assertTrue(0.0 <= float(m.min()) and float(m.max()) <= 1.0)
        self.assertTrue(all(m["status"] == "ok" for m in res["methods"]))

    def test_demo_splice_is_localised(self):
        truth = cv2.imread(str((__import__("tests.helpers", fromlist=["x"]).demo_dir()) / "splicing_truth_mask.png"), 0) > 127
        manipulated = splicing.run(preprocessing.prepare(_decode(demo_bytes("splicing", "manipulated"))))
        original = splicing.run(preprocessing.prepare(_decode(demo_bytes("splicing", "original"))))
        flagged = manipulated["heat"] >= 0.5
        self.assertGreater((flagged & truth).sum() / truth.sum(), 0.3)          # recall inside the pasted patch
        self.assertLess((flagged & ~truth).sum() / (~truth).sum(), 0.05)       # little outside it
        self.assertLess(float((original["heat"] >= 0.5).mean()), 0.01)          # control stays quiet
        self.assertGreater(float(manipulated["heat"].max()), float(original["heat"].max()))

    def test_a_failing_clue_does_not_stop_the_analysis(self):
        prep = preprocessing.prepare(noisy_scene())
        feats = splicing.extract_features(prep)
        feats["ela"] = None                      # breaks the ELA clue only
        res = splicing.analyze(prep, feats)
        statuses = {m["key"]: m["status"] for m in res["methods"]}
        self.assertEqual(statuses["ela"], "failed")
        self.assertEqual(statuses["noise"], "ok")
        self.assertNotIn("ela", res["maps"])

    def test_small_and_thin_images(self):
        for shape in ((64, 64), (64, 900), (900, 64)):
            img = np.random.default_rng(1).integers(60, 200, (*shape, 3), dtype=np.uint8)
            res = splicing.run(preprocessing.prepare(img))
            self.assertEqual(res["heat"].shape, shape)


if __name__ == "__main__":
    unittest.main()
