import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from app.services import demo_generator as dg


class DemoGeneratorTests(unittest.TestCase):
    def test_generates_three_labelled_demonstrations(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = dg.generate_all(Path(tmp), force=True)
            self.assertEqual({r["id"] for r in records}, {"copy_move", "splicing", "object_removal"})
            for r in records:
                original = cv2.imread(str(dg.demo_file(r["id"], "original", Path(tmp))))
                manipulated = cv2.imread(str(dg.demo_file(r["id"], "manipulated", Path(tmp))))
                truth = cv2.imread(str(dg.demo_file(r["id"], "truth_mask", Path(tmp))), 0)
                self.assertEqual(original.shape, manipulated.shape)
                self.assertGreater(int((truth > 0).sum()), 500)
                self.assertGreater(int(np.abs(original.astype(int) - manipulated.astype(int)).sum()), 10000)
            manifest = json.loads((Path(tmp) / "manifest.json").read_text())
            self.assertIn("Not real forensic evidence", manifest["note"])

    def test_generation_is_reproducible(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            dg.generate_all(Path(a), force=True)
            dg.generate_all(Path(b), force=True)
            for demo_id in ("copy_move", "splicing", "object_removal"):
                self.assertEqual((Path(a) / f"{demo_id}_manipulated.jpg").read_bytes(),
                                 (Path(b) / f"{demo_id}_manipulated.jpg").read_bytes())

    def test_demo_file_whitelist(self):
        self.assertIsNone(dg.demo_file("../../etc/passwd", "original"))
        self.assertIsNone(dg.demo_file("copy_move", "../secret"))

    def test_procedural_fallback_scene(self):
        a = dg.procedural_scene(1)
        b = dg.procedural_scene(1)
        self.assertEqual(a.shape, (400, 600, 3))
        self.assertTrue(np.array_equal(a, b))
        self.assertFalse(np.array_equal(a, dg.procedural_scene(2)))


if __name__ == "__main__":
    unittest.main()
