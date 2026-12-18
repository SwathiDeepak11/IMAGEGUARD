import unittest

import cv2
import numpy as np

from app import config
from app.services import heatmap


class HeatmapTests(unittest.TestCase):
    def setUp(self):
        self.h, self.w = 200, 300
        self.heat = np.zeros((self.h, self.w), np.float32)
        self.heat[50:110, 80:180] = 0.9          # strong block
        self.heat[10:14, 10:14] = 0.9            # speckle (must be removed)
        self.bgr = np.full((self.h, self.w, 3), 120, np.uint8)

    def test_binary_mask_threshold_and_cleaning(self):
        mask = heatmap.binary_mask(self.heat, 0.5)
        self.assertEqual(set(np.unique(mask).tolist()), {0, 255})
        self.assertGreater(int((mask[50:110, 80:180] > 0).sum()), 5000)
        self.assertEqual(int(mask[10:14, 10:14].sum()), 0)           # speckle removed
        self.assertEqual(int(heatmap.binary_mask(self.heat, 0.95).sum()), 0)

    def test_colorize_is_monotonic_and_deterministic(self):
        a = heatmap.colorize(self.heat)
        b = heatmap.colorize(self.heat)
        self.assertTrue(np.array_equal(a, b))
        self.assertEqual(a.shape, (self.h, self.w, 3))
        self.assertFalse(np.array_equal(a[0, 0], a[60, 100]))      # cold vs hot colours differ

    def test_overlay_only_changes_suspicious_pixels(self):
        mask = heatmap.binary_mask(self.heat, 0.5)
        overlay = heatmap.make_overlay(self.bgr, self.heat, mask)
        self.assertTrue(np.array_equal(overlay[150:190, 200:290], self.bgr[150:190, 200:290]))
        self.assertFalse(np.array_equal(overlay[70:90, 100:160], self.bgr[70:90, 100:160]))
        centre = overlay[80, 130].astype(int)       # BGR: red/purple, i.e. red channel dominates blue? both > green
        self.assertGreater(centre[2], centre[1])

    def test_regions_report_contributing_methods(self):
        mask = heatmap.binary_mask(self.heat, 0.5)
        strong = np.zeros_like(self.heat)
        strong[50:110, 80:180] = 0.8
        weak = np.zeros_like(self.heat)
        regions = heatmap.extract_regions(
            mask, {"splicing": self.heat},
            {("splicing", "ela"): strong, ("splicing", "noise"): weak},
            {("splicing", "ela"): "Error Level Analysis", ("splicing", "noise"): "Noise"},
            {"splicing": "Image splicing"},
        )
        self.assertEqual(len(regions), 1)
        r = regions[0]
        self.assertEqual(r["id"], 1)
        self.assertEqual(r["bbox"], {"x": 80, "y": 50, "width": 100, "height": 60})
        self.assertEqual([c["method"] for c in r["contributors"]], ["ela"])    # weak map is NOT credited
        self.assertAlmostEqual(r["area_percent"], 100 * 6000 / (self.h * self.w), delta=0.8)
        self.assertEqual(r["category_label"], "Image splicing")

    def test_no_region_when_nothing_is_hot(self):
        mask = heatmap.binary_mask(np.zeros((50, 50), np.float32))
        self.assertEqual(heatmap.extract_regions(mask, {"splicing": np.zeros((50, 50), np.float32)}, {}, {}, {}), [])

    def test_side_by_side(self):
        out = heatmap.side_by_side(self.bgr, self.bgr)
        self.assertEqual(out.shape[0], self.h)
        self.assertGreater(out.shape[1], 2 * self.w)

    def test_default_threshold_is_documented_value(self):
        self.assertEqual(config.DEFAULT_HEAT_THRESHOLD, 0.5)


if __name__ == "__main__":
    unittest.main()
