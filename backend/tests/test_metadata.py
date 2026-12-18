import unittest

import numpy as np
from PIL import Image

from app.services import metadata
from tests.helpers import encode, noisy_scene, pillow_bytes


class MetadataTests(unittest.TestCase):
    def test_file_properties_without_exif(self):
        data = encode(noisy_scene(), ".jpg", 90)
        meta = metadata.extract_metadata(data, "plain.jpg", len(data))
        self.assertEqual((meta["format"], meta["width"], meta["height"]), ("JPEG", 480, 320))
        self.assertEqual(meta["color_mode"], "RGB")
        self.assertEqual(meta["file_size_bytes"], len(data))
        self.assertFalse(meta["exif_available"])
        for key in ("camera_make", "camera_model", "creation_timestamp", "software"):
            self.assertIsNone(meta[key], key)            # nothing is invented
        self.assertIsNotNone(meta["estimated_jpeg_quality"])
        self.assertTrue(meta["notes"])                    # explains that EXIF is missing

    def test_reads_exif_fields(self):
        img = Image.fromarray(np.full((80, 120, 3), 140, np.uint8))
        exif = Image.Exif()
        exif[0x010F] = "TestCam Inc."
        exif[0x0110] = "TC-100"
        exif[0x0131] = "Adobe Photoshop 25.0"
        exif[0x0132] = "2024:05:06 07:08:09"
        data = pillow_bytes(img, "JPEG", exif=exif.tobytes(), quality=92)
        meta = metadata.extract_metadata(data, "exif.jpg", len(data))
        self.assertTrue(meta["exif_available"])
        self.assertEqual(meta["camera_make"], "TestCam Inc.")
        self.assertEqual(meta["camera_model"], "TC-100")
        self.assertEqual(meta["creation_timestamp"], "2024:05:06 07:08:09")
        self.assertIn("Photoshop", meta["software"])
        self.assertTrue(any("editing" in n for n in meta["notes"]))

    def test_png_and_dimensions(self):
        data = encode(noisy_scene(size=(200, 100)), ".png")
        meta = metadata.extract_metadata(data, "a.png", len(data))
        self.assertEqual(meta["format"], "PNG")
        self.assertIsNone(meta["estimated_jpeg_quality"])
        self.assertEqual(meta["megapixels"], 0.02)

    def test_jpeg_quality_estimate_tracks_quality(self):
        low = encode(noisy_scene(), ".jpg", 40)
        high = encode(noisy_scene(), ".jpg", 95)
        q_low = metadata.extract_metadata(low, "l.jpg", len(low))["estimated_jpeg_quality"]
        q_high = metadata.extract_metadata(high, "h.jpg", len(high))["estimated_jpeg_quality"]
        self.assertLess(q_low, q_high)
        self.assertAlmostEqual(q_high, 95, delta=6)


if __name__ == "__main__":
    unittest.main()
