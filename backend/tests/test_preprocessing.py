import unittest

import cv2
import numpy as np
from PIL import Image

from app import config
from app.services import preprocessing
from tests.helpers import encode, noisy_scene, pillow_bytes


class PreprocessingTests(unittest.TestCase):
    def test_prepare_builds_all_representations(self):
        prep = preprocessing.prepare(noisy_scene())
        h, w = prep.bgr.shape[:2]
        self.assertEqual(prep.gray.shape, (h, w))
        self.assertEqual(prep.gray.dtype, np.uint8)
        self.assertEqual(prep.lab.shape, (h, w, 3))
        self.assertEqual(prep.ycrcb.shape, (h, w, 3))
        self.assertTrue(0.0 <= prep.gray_f.min() and prep.gray_f.max() <= 1.0)
        self.assertFalse(prep.resized)
        self.assertEqual(prep.scale, 1.0)

    def test_oversized_image_is_resized_keeping_aspect_ratio(self):
        big = np.random.default_rng(0).integers(0, 255, (1500, 3000, 3), dtype=np.uint8)
        prep = preprocessing.prepare(big)
        self.assertTrue(prep.resized)
        self.assertEqual(max(prep.size), config.ANALYSIS_MAX_DIM)
        self.assertAlmostEqual(prep.width / prep.height, 2.0, delta=0.02)
        self.assertEqual(prep.original_size, (3000, 1500))

    def test_input_array_is_not_modified(self):
        img = noisy_scene()
        before = img.copy()
        preprocessing.prepare(img)
        self.assertTrue(np.array_equal(img, before))

    def test_normalize01(self):
        out = preprocessing.normalize01(np.array([[10, 20], [30, 50]], np.uint8))
        self.assertEqual((float(out.min()), float(out.max())), (0.0, 1.0))
        flat = preprocessing.normalize01(np.full((4, 4), 7, np.uint8))
        self.assertEqual(float(flat.max()), 0.0)

    def test_denoised_copy_differs_but_original_pixels_kept(self):
        prep = preprocessing.prepare(noisy_scene())
        self.assertFalse(np.array_equal(prep.gray, prep.gray_denoised))
        self.assertTrue(np.array_equal(prep.gray, cv2.cvtColor(prep.bgr, cv2.COLOR_BGR2GRAY)))

    def test_decodes_unusual_modes(self):
        rgba = Image.fromarray(np.dstack([np.full((70, 90, 3), 200, np.uint8), np.zeros((70, 90), np.uint8)]), "RGBA")
        out = preprocessing.load_bgr(pillow_bytes(rgba, "PNG"))
        self.assertEqual(out.shape, (70, 90, 3))
        self.assertGreater(int(out.mean()), 250)          # transparent -> flattened on white
        gray = Image.fromarray(np.full((70, 90), 120, np.uint8), "L")
        self.assertEqual(preprocessing.load_bgr(pillow_bytes(gray, "PNG")).shape, (70, 90, 3))
        sixteen = Image.fromarray((np.linspace(0, 65535, 70 * 90).reshape(70, 90)).astype(np.uint16))
        self.assertEqual(preprocessing.load_bgr(pillow_bytes(sixteen, "PNG")).shape, (70, 90, 3))

    def test_rejects_non_color_array(self):
        with self.assertRaises(ValueError):
            preprocessing.prepare(np.zeros((10, 10), np.uint8))


if __name__ == "__main__":
    unittest.main()
