import unittest

import numpy as np
from PIL import Image

from app import config
from app.services.validation import ImageValidationError, sanitize_filename, sniff_format, validate_image_bytes
from tests.helpers import encode, noisy_scene, pillow_bytes


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.jpg = encode(noisy_scene(), ".jpg")
        self.png = encode(noisy_scene(), ".png")

    def assertRejected(self, data, name, status=None, code=None):
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_bytes(data, name)
        if status:
            self.assertEqual(ctx.exception.status_code, status)
        if code:
            self.assertEqual(ctx.exception.code, code)

    def test_accepts_jpg_png_webp(self):
        info = validate_image_bytes(self.jpg, "photo.JPG")
        self.assertEqual((info.format, info.width, info.height), ("JPEG", 480, 320))
        self.assertEqual(validate_image_bytes(self.png, "a.png").format, "PNG")
        webp = pillow_bytes(Image.fromarray(np.zeros((80, 80, 3), np.uint8) + 90), "WEBP")
        self.assertEqual(validate_image_bytes(webp, "a.webp").format, "WEBP")
        self.assertEqual(validate_image_bytes(self.jpg, "a.jpeg").extension, ".jpg")

    def test_rejects_empty_and_unsupported_extension(self):
        self.assertRejected(b"", "a.jpg", 400, "empty_file")
        self.assertRejected(self.jpg, "a.gif", 415, "unsupported_extension")
        self.assertRejected(self.jpg, "noextension", 415)

    def test_rejects_content_that_is_not_an_image(self):
        self.assertRejected(b"<?php echo 1; ?>" * 50, "evil.jpg", 415, "content_mismatch")
        self.assertRejected(b"MZ\x90\x00" + b"\x00" * 200, "evil.png", 415)

    def test_rejects_extension_content_mismatch(self):
        self.assertRejected(self.png, "really_png.jpg", 415, "extension_mismatch")

    def test_rejects_truncated_image(self):
        self.assertRejected(self.jpg[: len(self.jpg) // 3], "cut.jpg", 422, "corrupt_image")

    def test_rejects_oversized_file(self):
        big = self.jpg + b"\x00" * (config.MAX_UPLOAD_BYTES + 10)
        self.assertRejected(big, "big.jpg", 413, "file_too_large")

    def test_rejects_tiny_image(self):
        small = encode(np.full((32, 32, 3), 128, np.uint8), ".png")
        self.assertRejected(small, "small.png", 422, "image_too_small")

    def test_sniff_and_sanitize(self):
        self.assertEqual(sniff_format(self.jpg), "JPEG")
        self.assertEqual(sniff_format(self.png), "PNG")
        self.assertIsNone(sniff_format(b"hello world"))
        for dangerous in ("../../etc/passwd.jpg", "..\\..\\win.ini.png", "a\x00b.jpg", "<script>.jpg", ""):
            clean = sanitize_filename(dangerous)
            self.assertNotIn("/", clean)
            self.assertNotIn("\\", clean)
            self.assertNotIn("<", clean)
            self.assertNotIn("\x00", clean)
            self.assertTrue(clean)
        self.assertLessEqual(len(sanitize_filename("x" * 500 + ".jpg")), 96)


if __name__ == "__main__":
    unittest.main()
