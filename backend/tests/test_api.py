import unittest

try:
    from fastapi.testclient import TestClient
    HAVE_API = True
except Exception:  # pragma: no cover - fastapi/httpx not installed
    HAVE_API = False

from tests.helpers import demo_bytes, encode, noisy_scene


@unittest.skipUnless(HAVE_API, "FastAPI / httpx are not installed in this environment")
class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.main import app

        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()          # runs start-up: folders, tables, demo generation

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    # ---- helpers ------------------------------------------------------- #
    def upload(self, data, name="forged.jpg", mime="image/jpeg"):
        return self.client.post("/api/upload", files={"file": (name, data, mime)})

    def analyze(self, inv_id, analysis_type="full"):
        r = self.client.post(f"/api/analyze/{inv_id}", json={"analysis_type": analysis_type})
        self.assertEqual(r.status_code, 202, r.text)
        return r

    # ---- tests ---------------------------------------------------------- #
    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["database"]["status"], "ok")
        self.assertIn("opencv", body["engine"])
        info = self.client.get("/api/info").json()
        self.assertEqual(info["max_upload_mb"], 15)
        self.assertEqual(len(info["analysis_types"]), 4)

    def test_upload_analyze_results_report_history_delete(self):
        r = self.upload(demo_bytes("splicing", "manipulated"), "composite.jpg")
        self.assertEqual(r.status_code, 201, r.text)
        up = r.json()
        inv_id = up["investigation_id"]
        self.assertRegex(inv_id, r"^IG-[0-9A-F]{10}$")
        self.assertEqual(up["metadata"]["format"], "JPEG")
        self.assertEqual(up["status"], "uploaded")

        self.analyze(inv_id, "splicing")
        status = self.client.get(f"/api/investigations/{inv_id}/status").json()
        self.assertEqual(status["status"], "completed")
        self.assertTrue(all(s["state"] == "done" for s in status["stages"]))
        self.assertEqual([s["key"] for s in status["stages"]],
                         ["uploading", "preprocessing", "features", "detection", "heatmap", "report"])

        detail = self.client.get(f"/api/investigations/{inv_id}").json()
        self.assertEqual(detail["assessment"], "suspicious")
        self.assertEqual(detail["category_key"], "splicing")
        self.assertGreaterEqual(detail["suspicion_score"], 55)
        self.assertGreaterEqual(detail["findings"]["region_count"], 1)
        self.assertEqual(self.client.get(f"/api/results/{inv_id}").json()["id"], inv_id)
        self.assertNotIn("/home", str(detail))                  # no filesystem paths leak
        self.assertNotIn("uploads/", str(detail["metadata"]))

        for name in ("original", "heat", "heatmap", "mask", "overlay"):
            img = self.client.get(detail["visualizations"][name])
            self.assertEqual(img.status_code, 200, name)
            self.assertTrue(img.headers["content-type"].startswith("image/"))
        dl = self.client.get(detail["visualizations"]["overlay"] + "?download=true")
        self.assertIn("attachment", dl.headers.get("content-disposition", ""))

        pdf = self.client.get(detail["report_url"])
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        again = self.client.post(f"/api/investigations/{inv_id}/report")
        self.assertEqual(again.status_code, 200)

        hist = self.client.get("/api/investigations", params={"search": "COMPOSITE", "assessment": "suspicious"}).json()
        self.assertTrue(any(i["id"] == inv_id for i in hist["items"]))
        self.assertTrue(any(i["thumbnail_url"] for i in hist["items"] if i["id"] == inv_id))

        self.assertEqual(self.client.delete(f"/api/investigations/{inv_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/investigations/{inv_id}").status_code, 404)
        self.assertEqual(self.client.get(detail["visualizations"]["overlay"]).status_code, 404)

    def test_original_image_is_reported_as_no_evidence(self):
        inv_id = self.upload(demo_bytes("splicing", "original"), "control.jpg").json()["investigation_id"]
        self.analyze(inv_id, "full")
        detail = self.client.get(f"/api/investigations/{inv_id}").json()
        self.assertEqual(detail["assessment"], "no_evidence")
        self.assertEqual(detail["findings"]["region_count"], 0)
        self.client.delete(f"/api/investigations/{inv_id}")

    def test_upload_validation_errors(self):
        self.assertEqual(self.upload(b"not an image at all", "evil.jpg").status_code, 415)
        self.assertEqual(self.upload(encode(noisy_scene(), ".png"), "wrong.jpg", "image/png").status_code, 415)
        self.assertEqual(self.upload(demo_bytes("splicing", "original"), "doc.pdf").status_code, 415)
        self.assertEqual(self.upload(b"", "empty.jpg").status_code, 400)
        too_big = self.upload(demo_bytes("splicing", "original") + b"\x00" * (15 * 1024 * 1024 + 5), "big.jpg")
        self.assertEqual(too_big.status_code, 413)
        body = self.upload(b"nope", "x.jpg").json()
        self.assertIn("detail", body)
        self.assertEqual(body["code"], "content_mismatch")

    def test_unknown_and_malformed_ids_and_path_traversal(self):
        self.assertEqual(self.client.post("/api/analyze/IG-AAAAAAAAAA", json={"analysis_type": "full"}).status_code, 404)
        self.assertEqual(self.client.get("/api/investigations/not-an-id").status_code, 404)
        self.assertEqual(self.client.get("/api/investigations/IG-AAAAAAAAAA/files/overlay.png").status_code, 404)
        inv_id = self.upload(demo_bytes("copy_move", "original"), "p.jpg").json()["investigation_id"]
        self.analyze(inv_id, "copy_move")
        for bad in ("..%2F..%2Fconfig.py", "..%5C..%5Cconfig.py", "overlay.png%00.jpg", "original.jpg/../../x.png", "heat.png "):
            r = self.client.get(f"/api/investigations/{inv_id}/files/{bad}")
            self.assertIn(r.status_code, (404, 422), bad)
        self.assertEqual(self.client.post(f"/api/analyze/{inv_id}", json={"analysis_type": "magic"}).status_code, 422)
        self.client.delete(f"/api/investigations/{inv_id}")

    def test_report_requires_finished_analysis(self):
        inv_id = self.upload(demo_bytes("copy_move", "original"), "n.jpg").json()["investigation_id"]
        self.assertEqual(self.client.get(f"/api/investigations/{inv_id}/report").status_code, 409)
        self.client.delete(f"/api/investigations/{inv_id}")

    def test_dashboard_and_clear_history_confirmation(self):
        before = self.client.get("/api/stats/dashboard").json()["total_analyzed"]
        inv_id = self.upload(demo_bytes("copy_move", "manipulated"), "d.jpg").json()["investigation_id"]
        self.analyze(inv_id, "copy_move")
        after = self.client.get("/api/stats/dashboard").json()
        self.assertEqual(after["total_analyzed"], before + 1)
        self.assertEqual(len(after["monthly"]), 12)
        self.assertIsNotNone(after["average_duration_seconds"])
        self.assertTrue(any(r["id"] == inv_id for r in after["recent"]))
        self.assertEqual(self.client.delete("/api/investigations").status_code, 400)       # needs confirm=true
        self.assertEqual(self.client.get(f"/api/investigations/{inv_id}").status_code, 200)
        cleared = self.client.delete("/api/investigations", params={"confirm": "true"})
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(self.client.get("/api/stats/dashboard").json()["total_analyzed"], 0)

    def test_demonstrations(self):
        gen = self.client.post("/api/demos/generate")
        self.assertEqual(gen.status_code, 200)
        demos = self.client.get("/api/demos").json()
        self.assertIn("not real forensic evidence", demos["notice"].lower())
        self.assertEqual({d["id"] for d in demos["demos"]}, {"copy_move", "splicing", "object_removal"})
        for d in demos["demos"]:
            self.assertTrue(d["generated"])
            for key in ("original_url", "manipulated_url", "truth_mask_url"):
                self.assertEqual(self.client.get(d[key]).status_code, 200)
        self.assertEqual(self.client.get("/api/demos/..%2Fx/original").status_code, 404)
        r = self.client.post("/api/demos/object_removal/analyze", json={"use": "manipulated"})
        self.assertEqual(r.status_code, 202, r.text)
        detail = self.client.get(f"/api/investigations/{r.json()['investigation_id']}").json()
        self.assertEqual(detail["status"], "completed")
        self.assertTrue(detail["is_demo"])
        self.assertEqual(detail["assessment"], "suspicious")
        self.assertIsNotNone(detail["findings"]["ground_truth_evaluation"])
        self.assertEqual(self.client.post("/api/demos/nope/analyze", json={}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
