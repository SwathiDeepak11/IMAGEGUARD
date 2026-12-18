"""Image metadata extraction (file properties + EXIF). Nothing is invented:
missing values are returned as ``None`` and shown as "Not available" by the UI."""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Dict, Optional, Union

from PIL import ExifTags, Image

EDITING_SOFTWARE = re.compile(
    r"photoshop|gimp|lightroom|affinity|paint\.net|pixlr|snapseed|picsart|canva|"
    r"illustrator|capture one|darktable|luminar|photoscape|fotor|krita", re.I)

_IFD_EXIF = 0x8769
_IFD_GPS = 0x8825


def _clean(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8", "ignore")
        except Exception:
            return None
    if hasattr(value, "numerator") and hasattr(value, "denominator"):
        try:
            if value.denominator == 0:
                return None
            f = float(value)
            return f"{f:.4g}"
        except Exception:
            return None
    if isinstance(value, (tuple, list)):
        parts = [_clean(v) for v in value]
        parts = [p for p in parts if p]
        return ", ".join(parts) if parts else None
    text = str(value).replace("\x00", "").strip()
    return text or None


def estimate_jpeg_quality(img: Image.Image) -> Optional[int]:
    """Approximate IJG quality from the luminance quantisation table."""
    try:
        tables = getattr(img, "quantization", None)
        if not tables:
            return None
        q = list(tables[0].values()) if isinstance(tables[0], dict) else list(tables[0])
        if len(q) != 64:
            return None
        std = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
               14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
               49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]
        # PIL stores tables in natural order for most builds; compare by sum, order independent
        scale = 100.0 * sum(q) / float(sum(std))
        quality = (200.0 - scale) / 2.0 if scale <= 100 else 5000.0 / scale
        return int(max(1, min(100, round(quality))))
    except Exception:
        return None


def extract_metadata(source: Union[str, Path, bytes], display_name: str, size_bytes: int) -> Dict[str, Any]:
    handle = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else open(source, "rb")
    try:
        with Image.open(handle) as img:
            img.load()
            width, height = img.size
            fmt = img.format
            mode = img.mode
            has_alpha = "A" in mode or "transparency" in img.info
            exif = img.getexif()
            tags: Dict[str, Any] = {}
            for tag_id, value in exif.items():
                tags[ExifTags.TAGS.get(tag_id, str(tag_id))] = value
            try:
                for tag_id, value in exif.get_ifd(_IFD_EXIF).items():
                    tags[ExifTags.TAGS.get(tag_id, str(tag_id))] = value
            except Exception:
                pass
            has_gps = False
            try:
                has_gps = bool(exif.get_ifd(_IFD_GPS))
            except Exception:
                pass
            jpeg_quality = estimate_jpeg_quality(img) if fmt == "JPEG" else None
            dpi = img.info.get("dpi")
    finally:
        handle.close()

    def pick(*names):
        for n in names:
            v = _clean(tags.get(n))
            if v:
                return v
        return None

    software = pick("Software")
    timestamp = pick("DateTimeOriginal", "DateTimeDigitized", "DateTime")
    exif_present = len(tags) > 0
    notes = []
    if software and EDITING_SOFTWARE.search(software):
        notes.append(f"The Software tag names an image-editing application ({software}). "
                     "This shows the file passed through that software; it does not prove a forgery.")
    if not exif_present and fmt == "JPEG":
        notes.append("This JPEG contains no EXIF data. Social-media platforms and editors often strip EXIF, "
                     "so the absence is a weak indicator at most.")

    return {
        "file_name": display_name,
        "format": fmt,
        "width": width,
        "height": height,
        "megapixels": round(width * height / 1e6, 2),
        "color_mode": mode,
        "has_alpha": bool(has_alpha),
        "file_size_bytes": int(size_bytes),
        "dpi": [round(float(d), 1) for d in dpi] if dpi else None,
        "estimated_jpeg_quality": jpeg_quality,
        "exif_available": exif_present,
        "camera_make": pick("Make"),
        "camera_model": pick("Model"),
        "lens_model": pick("LensModel"),
        "creation_timestamp": timestamp,
        "software": software,
        "exposure_time": pick("ExposureTime"),
        "f_number": pick("FNumber"),
        "iso": pick("ISOSpeedRatings", "PhotographicSensitivity"),
        "focal_length": pick("FocalLength"),
        "orientation": pick("Orientation"),
        "gps_data_present": has_gps,
        "notes": notes,
    }
