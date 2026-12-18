import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from app import config
from app.services import jsonutil, pipeline
from tests.helpers import copy_move_image, demo_dir, encode, noisy_scene, write_image


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_on(self, path, mode, **kw):
        stages = []
        result = pipeline.run_analysis(path, self.tmp / "out", mode, progress=stages.append, **kw)
        return result, stages

    def test_reports_real_stages_in_order(self):
        result, stages = self.run_on(demo_dir() / "splicing_manipulated.jpg", "full")
        self.assertEqual(stages, ["preprocessing", "features", "detection", "heatmap"])
        self.assertEqual([k for k, _ in pipeline.STAGES],
                         ["uploading", "preprocessing", "features", "detection", "heatmap", "report"])
        self.assertEqual(set(result["timings"]), {"preprocessing", "features", "detection", "heatmap"})

    def test_demo_manipulations_are_flagged_with_the_right_category(self):
        expected = {"copy_move": "Copy-move forgery", "splicing": "Image splicing",
                    "object_removal": "Object removal / inpainting"}
        for demo_id, label in expected.items():
            result, _ = self.run_on(demo_dir() / f"{demo_id}_manipulated.jpg", "full",
                                    truth_mask_path=demo_dir() / f"{demo_id}_truth_mask.png")
            self.assertEqual(result["assessment"], "suspicious", demo_id)
            self.assertEqual(result["category"], label, demo_id)
            self.assertGreaterEqual(result["suspicion_score"], config.SCORE_SUSPICIOUS)
            self.assertGreaterEqual(result["region_count"], 1)
            self.assertIsNotNone(result["ground_truth_evaluation"])

    def test_untouched_demo_originals_show_no_evidence(self):
        for demo_id in ("copy_move", "splicing", "object_removal"):
            result, _ = self.run_on(demo_dir() / f"{demo_id}_original.jpg", "full")
            self.assertEqual(result["assessment"], "no_evidence", demo_id)
            self.assertEqual(result["region_count"], 0)
            self.assertEqual(result["category"], "None detected")

    def test_selected_analysis_runs_only_that_family(self):
        result, _ = self.run_on(demo_dir() / "copy_move_manipulated.jpg", "copy_move")
        self.assertEqual({m["category"] for m in result["methods"]}, {"copy_move"})
        self.assertIn("copy_move_matches", result["visualizations"])
        self.assertNotIn("ela", result["visualizations"])
        result, _ = self.run_on(demo_dir() / "splicing_manipulated.jpg", "splicing")
        self.assertEqual({m["category"] for m in result["methods"]}, {"splicing"})
        self.assertIn("ela", result["visualizations"])

    def test_every_visualization_file_is_written_and_decodable(self):
        result, _ = self.run_on(demo_dir() / "splicing_manipulated.jpg", "full")
        for key in ("original", "heat", "heatmap", "mask", "overlay", "comparison", "thumb"):
            self.assertIn(key, result["visualizations"])
        for name in result["visualizations"].values():
            img = cv2.imread(str(self.tmp / "out" / name), cv2.IMREAD_UNCHANGED)
            self.assertIsNotNone(img, name)
        heat = cv2.imread(str(self.tmp / "out" / "heat.png"), cv2.IMREAD_UNCHANGED)
        self.assertEqual(heat.ndim, 2)                               # 8-bit grey heat for client-side thresholding

    def test_result_is_json_serialisable_and_has_required_fields(self):
        result, _ = self.run_on(demo_dir() / "copy_move_manipulated.jpg", "full")
        clean = jsonutil.jsonable(result)
        json.dumps(clean)
        for key in ("assessment", "assessment_label", "suspicion_score", "category", "region_count", "regions",
                    "methods", "explanations", "limitations", "duration_seconds", "image", "copy_move"):
            self.assertIn(key, clean)
        self.assertGreaterEqual(len(clean["limitations"]), 4)
        self.assertTrue(any("authentic-looking" in l.lower() for l in clean["limitations"]))
        r = clean["regions"][0]
        self.assertTrue(r["contributors"])                           # methods are named for each region

    def test_resized_large_image(self):
        forged, _ = copy_move_image()
        big = cv2.resize(forged, None, fx=3.2, fy=3.2, interpolation=cv2.INTER_CUBIC)   # > 1024 px
        path = write_image(self.tmp, "big.jpg", encode(big, ".jpg", 92))
        result, _ = self.run_on(path, "copy_move")
        self.assertTrue(result["image"]["resized"])
        self.assertEqual(max(result["image"]["analysis_width"], result["image"]["analysis_height"]), config.ANALYSIS_MAX_DIM)
        self.assertEqual(result["image"]["original_width"], big.shape[1])

    def test_unusual_images_do_not_crash(self):
        rng = np.random.default_rng(0)
        cases = {
            "flat": np.full((200, 200, 3), 90, np.uint8),
            "thin": rng.integers(0, 255, (64, 1400, 3), dtype=np.uint8),
            "tiny": rng.integers(0, 255, (64, 64, 3), dtype=np.uint8),
            "gradient": np.dstack([np.tile(np.linspace(0, 255, 300, dtype=np.uint8), (200, 1))] * 3),
        }
        for name, img in cases.items():
            path = write_image(self.tmp, f"{name}.png", encode(img, ".png"))
            result, _ = self.run_on(path, "full")
            self.assertIn(result["assessment"], ("no_evidence", "suspicious", "inconclusive"), name)
            self.assertTrue(0 <= result["suspicion_score"] <= 100)

    def test_small_image_is_marked_inconclusive_not_clean(self):
        img = np.random.default_rng(2).integers(0, 255, (120, 120, 3), dtype=np.uint8)
        path = write_image(self.tmp, "small.png", encode(img, ".png"))
        result, _ = self.run_on(path, "full")
        if result["assessment"] != "suspicious":
            self.assertEqual(result["assessment"], "inconclusive")

    def test_detector_failure_gives_partial_result(self):
        from app.services import splicing
        original = splicing.extract_features

        def boom(prep):
            raise RuntimeError("simulated failure")

        splicing.extract_features = boom
        try:
            result, _ = self.run_on(demo_dir() / "copy_move_manipulated.jpg", "full")
        finally:
            splicing.extract_features = original
        self.assertTrue(any("splicing" in w.lower() and "failed" in w.lower() for w in result["warnings"]))
        self.assertEqual(result["assessment"], "suspicious")           # copy-move still reported

    def test_unknown_analysis_type_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.run_analysis(demo_dir() / "copy_move_original.jpg", self.tmp / "o", "magic")


if __name__ == "__main__":
    unittest.main()
