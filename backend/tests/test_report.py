import re
import tempfile
import unittest
from pathlib import Path

from app.services import metadata, pipeline, report_generator
from tests.helpers import demo_dir


class ReportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def build(self, demo_id="splicing", name='weird <name> & "quotes".jpg', is_demo=True, mode="full"):
        src = demo_dir() / f"{demo_id}_manipulated.jpg"
        out = self.tmp / "results"
        findings = pipeline.run_analysis(src, out, mode, truth_mask_path=demo_dir() / f"{demo_id}_truth_mask.png")
        meta = metadata.extract_metadata(src, name, src.stat().st_size)
        record = {"id": "IG-ABCDEF1234", "original_filename": name, "created_at": "2026-11-28T10:11:12Z", "is_demo": is_demo}
        pdf = report_generator.generate_report(record, findings, meta, out, self.tmp / "report.pdf")
        return pdf, findings

    def test_pdf_is_a_real_multi_page_document(self):
        pdf, _ = self.build()
        data = pdf.read_bytes()
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", data[-2048:])
        self.assertGreater(len(data), 50_000)                 # embeds the evidence images
        pages = re.findall(rb"/Type\s*/Page\b(?!s)", data)
        self.assertGreaterEqual(len(pages), 2)
        self.assertGreaterEqual(data.count(b"/Subtype /Image") + data.count(b"/Subtype/Image"), 4)

    def test_report_for_copy_move_includes_match_image_and_handles_missing_pieces(self):
        pdf, findings = self.build("copy_move", is_demo=False, mode="copy_move")
        self.assertIn("copy_move_matches", findings["visualizations"])
        self.assertGreater(pdf.stat().st_size, 30_000)

    def test_report_survives_missing_images(self):
        pdf, findings = self.build()
        (self.tmp / "results" / "overlay.png").unlink()
        record = {"id": "IG-ABCDEF1234", "original_filename": "x.jpg", "created_at": None, "is_demo": False}
        again = report_generator.generate_report(record, findings, {}, self.tmp / "results", self.tmp / "again.pdf")
        self.assertTrue(again.read_bytes().startswith(b"%PDF-"))

    def test_text_sanitiser_escapes_markup_and_non_latin1(self):
        self.assertEqual(report_generator._t("<b>&"), "&lt;b&gt;&amp;")
        self.assertEqual(report_generator._t(None), "Not available")
        self.assertNotIn("\u2265", report_generator._t("score \u2265 55"))


if __name__ == "__main__":
    unittest.main()
