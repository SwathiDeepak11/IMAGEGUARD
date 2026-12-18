import unittest

import cv2
import numpy as np

from app.services import heatmap, object_removal, preprocessing
from tests.helpers import demo_bytes, demo_dir, noisy_scene


def _decode(b):
    return cv2.imdecode(np.frombuffer(b, np.uint8), 1)


class ObjectRemovalTests(unittest.TestCase):
    def test_flags_inpainted_region_but_not_original(self):
        truth = cv2.imread(str(demo_dir() / "object_removal_truth_mask.png"), 0) > 127
        manipulated = object_removal.run(preprocessing.prepare(_decode(demo_bytes("object_removal", "manipulated"))))
        original = object_removal.run(preprocessing.prepare(_decode(demo_bytes("object_removal", "original"))))
        self.assertTrue(manipulated["noise_floor_ok"])
        flagged = manipulated["heat"] >= 0.5
        self.assertGreater((flagged & truth).sum() / truth.sum(), 0.2)
        self.assertLess((flagged & ~truth).sum() / (~truth).sum(), 0.02)
        self.assertEqual(int(heatmap.binary_mask(original["heat"]).sum()), 0)   # no region survives the size filter

    def test_all_six_clues_are_reported(self):
        res = object_removal.run(preprocessing.prepare(noisy_scene()))
        self.assertEqual({m["key"] for m in res["methods"]}, set(object_removal.METHOD_INFO))

    def test_noise_free_image_skips_noise_clues(self):
        smooth = np.zeros((300, 400, 3), np.uint8)
        smooth[:] = np.linspace(40, 220, 400, dtype=np.uint8)[None, :, None]
        res = object_removal.run(preprocessing.prepare(smooth))
        self.assertFalse(res["noise_floor_ok"])
        skipped = [m["key"] for m in res["methods"] if m["status"] == "skipped"]
        self.assertIn("noise_low", skipped)
        self.assertLess(float(res["heat"].max()), 0.5)       # cannot reach the detection threshold

    def test_inpainting_a_noisy_scene_is_detected(self):
        img = noisy_scene(seed=5, size=(480, 360), sigma=3.5)
        mask = np.zeros(img.shape[:2], np.uint8)
        cv2.circle(mask, (240, 180), 45, 255, -1)
        out = cv2.inpaint(img, mask, 5, cv2.INPAINT_TELEA)
        res = object_removal.run(preprocessing.prepare(out))
        inside = res["heat"][mask > 0]
        outside = res["heat"][mask == 0]
        self.assertGreater(float(inside.mean()), float(outside.mean()) * 3)


if __name__ == "__main__":
    unittest.main()
