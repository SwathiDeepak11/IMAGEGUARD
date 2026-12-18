"""Upload validation: extension, size, real file content and decodability."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, UnidentifiedImageError

from .. import config

_MAGIC = (
    (b"\xff\xd8\xff", "JPEG"),
    (b"\x89PNG\r\n\x1a\n", "PNG"),
)
_FORMAT_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"},
}


class ImageValidationError(Exception):
    """Raised for any rejected upload. ``status_code`` maps onto HTTP."""

    def __init__(self, message: str, status_code: int = 400, code: str = "invalid_image"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


@dataclass
class ValidatedImage:
    format: str
    extension: str
    width: int
    height: int
    mode: str
    size_bytes: int
    display_name: str


def sanitize_filename(name: Optional[str]) -> str:
    """Return a harmless display name (never used to build a storage path)."""
    base = (name or "image").replace("\\", "/").split("/")[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base)
    base = re.sub(r"[^\w.\- ()\[\]]", "_", base, flags=re.UNICODE).strip(" .")
    if not base:
        base = "image"
    if len(base) > 96:
        stem, dot, ext = base.rpartition(".")
        base = (stem[: 96 - len(ext) - 1] + "." + ext) if dot else base[:96]
    return base[:96]


def sniff_format(data: bytes) -> Optional[str]:
    """Identify the real container format from the first bytes."""
    for magic, name in _MAGIC:
        if data.startswith(magic):
            return name
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def validate_image_bytes(data: bytes, filename: Optional[str]) -> ValidatedImage:
    """Validate an uploaded file held in memory.

    Checks (in order): not empty, size limit, extension, magic bytes,
    extension/content agreement, full decode, dimensions.
    """
    display = sanitize_filename(filename)
    ext = Path(display).suffix.lower()

    if not data:
        raise ImageValidationError("The uploaded file is empty.", 400, "empty_file")
    if len(data) > config.MAX_UPLOAD_BYTES:
        mb = config.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise ImageValidationError(
            f"The file is {len(data) / (1024 * 1024):.1f} MB. The maximum allowed size is {mb} MB.",
            413,
            "file_too_large",
        )
    if ext not in config.ALLOWED_EXTENSIONS:
        raise ImageValidationError(
            "Unsupported file type. Upload a JPG, JPEG, PNG or WEBP image.", 415, "unsupported_extension"
        )

    real = sniff_format(data)
    if real is None:
        raise ImageValidationError(
            "The file content is not a valid JPEG, PNG or WEBP image, even though the extension says it is.",
            415,
            "content_mismatch",
        )
    if ext not in _FORMAT_EXTENSIONS[real]:
        raise ImageValidationError(
            f"The file extension '{ext}' does not match its content, which is {real}. "
            "Rename the file with the correct extension and try again.",
            415,
            "extension_mismatch",
        )

    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()  # structural check, does not decode pixels
        with Image.open(io.BytesIO(data)) as img:
            img.load()  # full decode catches truncated / corrupt data
            width, height = img.size
            mode = img.mode
            fmt = (img.format or real).upper()
    except Image.DecompressionBombError:
        raise ImageValidationError("The image has too many pixels to process safely.", 413, "too_many_pixels")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise ImageValidationError(
            "The image appears to be corrupt or truncated and cannot be decoded.", 422, "corrupt_image"
        )

    if fmt not in config.ALLOWED_FORMATS:
        raise ImageValidationError("Unsupported image format.", 415, "unsupported_format")
    if width < config.MIN_IMAGE_SIDE or height < config.MIN_IMAGE_SIDE:
        raise ImageValidationError(
            f"The image is {width}x{height}px. Both sides must be at least {config.MIN_IMAGE_SIDE}px.",
            422,
            "image_too_small",
        )
    if width * height > config.MAX_IMAGE_PIXELS:
        raise ImageValidationError(
            f"The image has {width * height / 1e6:.0f} megapixels. The limit is "
            f"{config.MAX_IMAGE_PIXELS / 1e6:.0f} megapixels.",
            413,
            "too_many_pixels",
        )

    return ValidatedImage(
        format=fmt,
        extension=".jpg" if fmt == "JPEG" else f".{fmt.lower()}",
        width=width,
        height=height,
        mode=mode,
        size_bytes=len(data),
        display_name=display,
    )
